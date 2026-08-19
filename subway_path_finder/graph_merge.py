from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import networkx as nx


class GraphMergeError(Exception):
    """
    노선별 그래프 + 환승간선 그래프 json을 하나의 역 그래프로 병합하는
    과정에서 발생한 오류.
    """

    pass


@dataclass(frozen=True)
class StationSegment:
    """
    역 그래프 json 파일 하나를 표현한다.

    환승역은 노선별 세그먼트(예: 8호선, 수인분당선)와
    환승간선 세그먼트(TRANSFER_TRUNK)로 나뉘어 여러 개의 StationSegment로 존재하고,
    환승역이 아닌 역은 단일 StationSegment로 존재한다.
    """

    path: Path
    data: dict

    @property
    def station_code(self) -> str:
        return self.data["station_code"]

    @property
    def parent_station_code(self) -> str:
        # parent_station_code가 없으면 물리적으로 분리되지 않은 단일 역으로 취급한다.
        return self.data.get("parent_station_code", self.data["station_code"])

    @property
    def nodes(self) -> list[dict]:
        return self.data.get("nodes", [])

    @property
    def edges(self) -> list[dict]:
        return self.data.get("edges", [])

    @property
    def interfaces(self) -> list[dict]:
        return self.data.get("interfaces", [])


def load_segment(path: str | Path) -> StationSegment:
    path = Path(path)
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return StationSegment(path=path, data=data)


def load_segments(paths: Iterable[str | Path]) -> list[StationSegment]:
    return [load_segment(path) for path in paths]


def _is_transfer_trunk_segment(data: dict) -> bool:
    return data.get("line") == "TRANSFER_TRUNK" or data.get("segment") == "TRANSFER_TRUNK"


def find_station_segment_files(
    data_dir: str | Path,
    parent_station_code: str,
    *,
    include_transfer_trunk: bool = True,
) -> list[Path]:
    """
    data_dir 아래의 모든 *.json 파일 중 parent_station_code가 일치하는
    파일 경로를 찾는다.

    환승역: 노선별 그래프 파일들과 환승간선 그래프 파일이 모두 매칭되어 함께 반환된다.
    비환승역: 해당 역의 단일 그래프 파일만 매칭되어 반환된다.

    즉 이 함수 하나로 환승역/비환승역 구분 없이 특정 역(parent_station_code)에
    필요한 모든 세그먼트 파일을 동일한 방식으로 찾을 수 있다.

    include_transfer_trunk=False로 호출하면 환승간선(TRANSFER_TRUNK) 세그먼트
    파일은 제외하고 노선별 파일만 반환한다.
    """

    data_dir = Path(data_dir)
    matches = []

    for path in sorted(data_dir.rglob("*.json")):
        try:
            with path.open(encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue

        if data.get("parent_station_code") != parent_station_code:
            continue

        if not include_transfer_trunk and _is_transfer_trunk_segment(data):
            continue

        matches.append(path)

    return matches


def _merge_nodes(segments: list[StationSegment], graph: nx.DiGraph) -> None:
    internal_defs: dict[str, tuple[StationSegment, dict]] = {}
    external_refs: dict[str, list[tuple[StationSegment, dict]]] = defaultdict(list)

    for segment in segments:
        for node in segment.nodes:
            node_id = node["id"]

            if node.get("external"):
                external_refs[node_id].append((segment, node))
                continue

            if node_id in internal_defs:
                prev_segment, _ = internal_defs[node_id]
                raise GraphMergeError(
                    f"노드 id '{node_id}'가 서로 다른 파일에서 중복 정의되었습니다: "
                    f"{prev_segment.path} / {segment.path}"
                )

            internal_defs[node_id] = (segment, node)

    # external=true 노드는 다른 세그먼트 파일에 정의된 노드를 그대로 참조하는
    # 경계 노드다. 그 원본 정의(internal 정의)가 병합 대상에 포함되어 있지 않으면
    # 환승 경로가 끊어지므로, 반드시 함께 병합하도록 강제한다.
    missing_refs = set(external_refs) - set(internal_defs)

    if missing_refs:
        details = []

        for node_id in sorted(missing_refs):
            segment, node = external_refs[node_id][0]
            defined_in = node.get("defined_in", "알 수 없는 파일")
            details.append(
                f"'{node_id}' (참조 파일: {segment.path.name}, 원본 파일: {defined_in})"
            )

        raise GraphMergeError(
            "환승/외부 참조 노드의 원본 정의 파일이 병합 대상에 포함되지 않았습니다. "
            "환승역은 관련된 모든 노선 세그먼트 + 환승간선 세그먼트 파일을 "
            "함께 전달해야 합니다: " + "; ".join(details)
        )

    for node_id, (segment, node) in internal_defs.items():
        attrs = {
            key: value
            for key, value in node.items()
            if key not in ("id", "external", "defined_in")
        }
        attrs["source_file"] = str(segment.path)
        graph.add_node(node_id, **attrs)


def _merge_edges(segments: list[StationSegment], graph: nx.DiGraph) -> None:
    edge_owner: dict[tuple[str, str], StationSegment] = {}

    for segment in segments:
        for edge in segment.edges:
            source = edge["source"]
            target = edge["target"]

            for endpoint in (source, target):
                if endpoint not in graph:
                    raise GraphMergeError(
                        f"{segment.path} 의 edge '{edge.get('id', f'{source}->{target}')}'가 "
                        f"참조하는 노드 '{endpoint}'가 병합된 노드 목록에 없습니다."
                    )

            key = (source, target)
            attrs = {
                attr_key: attr_value
                for attr_key, attr_value in edge.items()
                if attr_key not in ("source", "target")
            }

            if key in edge_owner:
                existing = graph.edges[key]

                if existing.get("id") == attrs.get("id"):
                    # 동일한 edge가 여러 파일에서 참조된 경우(중복)는 허용한다.
                    continue

                raise GraphMergeError(
                    f"'{source}' -> '{target}' 구간에 서로 다른 파일에서 정의된 edge가 "
                    f"충돌합니다: {edge_owner[key].path.name}({existing.get('id')}) vs "
                    f"{segment.path.name}({attrs.get('id')})"
                )

            attrs["source_file"] = str(segment.path)
            graph.add_edge(source, target, **attrs)
            edge_owner[key] = segment


def _validate_interfaces(
    segments: list[StationSegment],
    graph: nx.DiGraph,
    *,
    validate_connects_to_node: bool = True,
) -> None:
    for segment in segments:
        for interface in segment.interfaces:
            node_id = interface.get("node_id")
            connects_to_node = interface.get("connects_to_node")

            if node_id not in graph:
                raise GraphMergeError(
                    f"{segment.path} 의 interface 노드 '{node_id}'가 "
                    "병합된 그래프에 없습니다."
                )

            if not validate_connects_to_node:
                # 환승간선 세그먼트를 의도적으로 제외한 병합에서는
                # interface가 가리키는 상대 노드(환승간선 쪽)가 그래프에
                # 없는 것이 정상이므로 이 검사를 건너뛴다.
                continue

            if connects_to_node and connects_to_node not in graph:
                connects_to_file = interface.get("connects_to_file", "알 수 없는 파일")
                raise GraphMergeError(
                    f"{segment.path} 의 interface가 참조하는 노드 "
                    f"'{connects_to_node}'가 병합 대상에 포함되지 않았습니다. "
                    f"'{connects_to_file}' 파일이 함께 전달되었는지 확인하세요."
                )


def merge_station_segments(
    segments: list[StationSegment],
    *,
    validate_interfaces: bool = True,
) -> nx.DiGraph:
    """
    같은 역(parent_station_code)에 속한 세그먼트들을 하나의 nx.DiGraph로 병합한다.

    - 환승역 + 환승간선 포함: 노선별 세그먼트 + 환승간선 세그먼트를 모두 넘기면
      경계 노드(external=true)를 기준으로 하나의 그래프로 합쳐져
      노선 간 환승 경로까지 탐색할 수 있다.
    - 환승역 + 환승간선 미포함: 노선별 세그먼트만 넘기면 각 노선의 노드/edge를
      하나의 그래프에 모으기만 하고, 두 노선을 잇는 환승 경로는 만들어지지 않는다
      (환승간선 파일이 없으므로 물리적으로 연결할 방법이 없다).
      이때 노선 파일의 interfaces가 가리키는 환승간선 쪽 노드는 그래프에
      없는 것이 정상이므로 validate_interfaces=False로 호출해 그 검증을 끈다.
    - 비환승역: 세그먼트가 하나뿐이므로 사실상 원본 그래프를 그대로 반환한다.

    세그먼트 목록의 순서와 무관하게 동일한 결과를 만든다.
    """

    if not segments:
        raise GraphMergeError("병합할 세그먼트가 없습니다.")

    parent_codes = {segment.parent_station_code for segment in segments}

    if len(parent_codes) > 1:
        raise GraphMergeError(
            "서로 다른 parent_station_code를 가진 세그먼트는 함께 병합할 수 없습니다: "
            f"{sorted(parent_codes)}"
        )

    graph = nx.DiGraph()
    graph.graph["parent_station_code"] = next(iter(parent_codes))
    graph.graph["segments"] = [
        {
            "station_code": segment.station_code,
            "line": segment.data.get("line"),
            "segment": segment.data.get("segment"),
            "source_file": str(segment.path),
        }
        for segment in segments
    ]

    _merge_nodes(segments, graph)
    _merge_edges(segments, graph)
    _validate_interfaces(
        segments,
        graph,
        validate_connects_to_node=validate_interfaces,
    )

    return graph


def build_station_graph(
    paths: Iterable[str | Path],
    *,
    validate_interfaces: bool = True,
) -> nx.DiGraph:
    """
    역 그래프 json 파일 경로들을 받아 병합된 하나의 그래프를 만든다.

    환승역이고 환승 경로까지 필요하면 노선별 파일 + 환승간선 파일 경로를 모두 전달하고,
    환승간선 없이 노선별 파일만 병합하려면 validate_interfaces=False와 함께
    노선별 파일 경로만 전달하면 된다.
    비환승역이면 해당 역의 단일 파일 경로만 전달하면 된다.
    """

    segments = load_segments(paths)
    return merge_station_segments(segments, validate_interfaces=validate_interfaces)


def build_station_graph_from_directory(
    data_dir: str | Path,
    parent_station_code: str,
    *,
    include_transfer_trunk: bool = True,
) -> nx.DiGraph:
    """
    data_dir에서 parent_station_code에 해당하는 세그먼트 파일을 찾아
    자동으로 병합한 그래프를 만든다.

    환승역/비환승역 여부를 호출하는 쪽에서 알 필요가 없다:
    해당 역에 파일이 하나뿐이면 그 파일만 사용하고,
    여러 개(노선별 + 환승간선)이면 모두 병합한다.

    include_transfer_trunk(기본 True): 환승간선(TRANSFER_TRUNK) 세그먼트까지
    포함해 병합할지 여부.
        - True: 환승간선 파일까지 함께 병합해 노선 간 환승 경로를 탐색할 수 있는
          그래프를 만든다(환승간선 파일이 없으면 그냥 노선 파일들만 병합된다).
        - False: 환승간선 파일은 제외하고 노선별 파일만 interfaces 검증 없이
          병합한다. 이 경우 두 노선은 하나의 그래프 안에 함께 존재하지만
          서로 연결되어 있지는 않다(환승 경로 탐색 불가).
    """

    paths = find_station_segment_files(
        data_dir,
        parent_station_code,
        include_transfer_trunk=include_transfer_trunk,
    )

    if not paths:
        raise GraphMergeError(
            f"'{parent_station_code}'에 해당하는 그래프 파일을 찾지 못했습니다: {data_dir}"
        )

    return build_station_graph(paths, validate_interfaces=include_transfer_trunk)
