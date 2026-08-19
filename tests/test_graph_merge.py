import json
from pathlib import Path

import pytest

from subway_path_finder.graph_merge import (
    GraphMergeError,
    StationSegment,
    build_station_graph,
    build_station_graph_from_directory,
    find_station_segment_files,
    load_segment,
    merge_station_segments,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MORAN_DIR = DATA_DIR / "moran"
SHARED_BOUNDARY_DIR = DATA_DIR / "sample_shared_boundary"


def test_find_station_segment_files_transfer_station_returns_all_three_files():
    paths = find_station_segment_files(DATA_DIR, "MOR")

    names = {path.name for path in paths}
    assert names == {
        "moran_line8_graph.json",
        "moran_suinbundang_graph.json",
        "moran_transfer_trunk_graph.json",
    }


def test_find_station_segment_files_nontransfer_station_returns_single_file():
    paths = find_station_segment_files(DATA_DIR, "SAMPLE")

    assert [path.name for path in paths] == ["sample_station_graph.json"]


def test_build_station_graph_from_directory_merges_transfer_station():
    graph = build_station_graph_from_directory(DATA_DIR, "MOR")

    # 8호선 대합실, 수인분당선 대합실, 환승통로 노드가 모두 하나의 그래프에 있어야 한다.
    assert "MOR_L8_CONCOURSE_B1" in graph
    assert "MOR_SB_CONCOURSE_B1" in graph
    assert "MOR_TRANSFER_PASSAGE_B1" in graph

    # 8호선 승강장, 수인분당선 승강장 노드도 모두 존재해야 한다.
    assert "MOR_L8_PLATFORM_SUJIN" in graph
    assert "MOR_SB_PLATFORM_YATAP" in graph

    # external 노드는 원본 정의로 대체되어 external 플래그가 남지 않아야 한다.
    assert graph.nodes["MOR_L8_CONCOURSE_B1"].get("external") is not True

    # 환승통로 -> 각 노선 대합실 edge가 병합되어 있어야 한다.
    assert graph.has_edge("MOR_TRANSFER_PASSAGE_B1", "MOR_L8_CONCOURSE_B1")
    assert graph.has_edge("MOR_TRANSFER_PASSAGE_B1", "MOR_SB_CONCOURSE_B1")


def test_build_station_graph_from_directory_nontransfer_station_matches_single_file():
    graph = build_station_graph_from_directory(DATA_DIR, "SAMPLE")

    assert set(graph.nodes) == {
        "SAMPLE_EXIT_1",
        "SAMPLE_CONCOURSE_B1",
        "SAMPLE_EV_B1",
        "SAMPLE_EV_B2",
        "SAMPLE_PLATFORM",
    }
    assert graph.has_edge("SAMPLE_EXIT_1", "SAMPLE_CONCOURSE_B1")


def test_merge_order_independent():
    paths = find_station_segment_files(DATA_DIR, "MOR")

    graph_forward = build_station_graph(paths)
    graph_reversed = build_station_graph(list(reversed(paths)))

    assert set(graph_forward.nodes) == set(graph_reversed.nodes)
    assert set(graph_forward.edges) == set(graph_reversed.edges)


def test_merge_without_transfer_trunk_file_succeeds_without_any_flag():
    line8_path = MORAN_DIR / "moran_line8_graph.json"
    suinbundang_path = MORAN_DIR / "moran_suinbundang_graph.json"

    # 환승간선 파일 없이 노선 파일만 넘겨도, 환승간선 세그먼트가 없다는 것을
    # 자동으로 인식해 interfaces 검증을 건너뛰므로 True/False를 직접
    # 지정하지 않아도 병합이 성공해야 한다.
    graph = build_station_graph([line8_path, suinbundang_path])

    assert "MOR_L8_CONCOURSE_B1" in graph
    assert "MOR_SB_CONCOURSE_B1" in graph


def test_merge_can_force_strict_interface_validation_even_without_trunk():
    line8_path = MORAN_DIR / "moran_line8_graph.json"
    suinbundang_path = MORAN_DIR / "moran_suinbundang_graph.json"

    # 자동 판단을 덮어써서 명시적으로 엄격한 검증을 강제할 수도 있다.
    with pytest.raises(GraphMergeError):
        build_station_graph(
            [line8_path, suinbundang_path],
            validate_interfaces=True,
        )


def test_merge_raises_for_unknown_parent_station_code():
    with pytest.raises(GraphMergeError):
        build_station_graph_from_directory(DATA_DIR, "NOT_A_REAL_STATION")


def test_find_station_segment_files_can_exclude_transfer_trunk():
    paths = find_station_segment_files(DATA_DIR, "MOR", include_transfer_trunk=False)

    names = {path.name for path in paths}
    assert names == {
        "moran_line8_graph.json",
        "moran_suinbundang_graph.json",
    }


def test_build_station_graph_from_directory_without_transfer_trunk_merges_both_lines():
    graph = build_station_graph_from_directory(
        DATA_DIR,
        "MOR",
        include_transfer_trunk=False,
    )

    # 환승간선 파일 없이도 두 노선의 노드가 모두 하나의 그래프에 담겨야 한다.
    assert "MOR_L8_CONCOURSE_B1" in graph
    assert "MOR_SB_CONCOURSE_B1" in graph
    assert "MOR_L8_PLATFORM_SUJIN" in graph
    assert "MOR_SB_PLATFORM_YATAP" in graph

    # 환승간선 파일의 노드는 애초에 병합 대상이 아니므로 존재하지 않는다.
    assert "MOR_TRANSFER_PASSAGE_B1" not in graph

    # 환승간선이 없으므로 두 노선을 잇는 edge도 없다(환승 경로 탐색 불가).
    assert not graph.has_edge("MOR_L8_CONCOURSE_B1", "MOR_SB_CONCOURSE_B1")
    assert not any(
        target.startswith("MOR_SB_") for target in graph.successors("MOR_L8_CONCOURSE_B1")
    )


def test_build_station_graph_without_transfer_trunk_file_does_not_need_validate_interfaces_flag():
    line8_path = MORAN_DIR / "moran_line8_graph.json"
    suinbundang_path = MORAN_DIR / "moran_suinbundang_graph.json"

    # validate_interfaces=False를 명시해도(기본 자동 판단과 동일하게) 병합이 성공한다.
    graph = build_station_graph(
        [line8_path, suinbundang_path],
        validate_interfaces=False,
    )

    assert "MOR_L8_CONCOURSE_B1" in graph
    assert "MOR_SB_CONCOURSE_B1" in graph


def test_shared_boundary_node_without_transfer_trunk_connects_both_lines():
    """
    환승간선 파일이 아예 없는 역: 두 노선 파일이 같은 경계 노드 id
    (SHARED_CONCOURSE_B1)를 external 표시 없이 각자 정의하고 있다.

    include_transfer_trunk/validate_interfaces를 아무것도 지정하지 않아도
    자동으로 두 정의가 하나의 노드로 합쳐져 두 노선이 이어져야 한다.
    """

    graph = build_station_graph_from_directory(DATA_DIR, "SHARED")

    assert "SHARED_A_PLATFORM" in graph
    assert "SHARED_B_PLATFORM" in graph

    # 공유 노드가 하나로 합쳐져 두 노선 모두에서 접근 가능해야 한다.
    assert graph.has_edge("SHARED_A_PLATFORM", "SHARED_CONCOURSE_B1")
    assert graph.has_edge("SHARED_CONCOURSE_B1", "SHARED_B_PLATFORM")

    # 병합된 노드는 두 파일 모두를 출처로 기록해야 한다.
    source_files = graph.nodes["SHARED_CONCOURSE_B1"]["source_files"]
    assert len(source_files) == 2
    assert any("shared_line_a_graph.json" in path for path in source_files)
    assert any("shared_line_b_graph.json" in path for path in source_files)


def test_shared_boundary_node_merge_order_independent():
    paths = find_station_segment_files(DATA_DIR, "SHARED")

    graph_forward = build_station_graph(paths)
    graph_reversed = build_station_graph(list(reversed(paths)))

    assert set(graph_forward.nodes) == set(graph_reversed.nodes)
    assert set(graph_forward.edges) == set(graph_reversed.edges)


def _multi_transfer_segments(*, second_passage_id="MULTI_PASSAGE_2"):
    trunk = StationSegment(
        path=Path("multi_transfer_trunk.json"),
        data={
            "station_code": "MULTI_TRUNK",
            "parent_station_code": "MULTI",
            "line": "TRANSFER_TRUNK",
            "segment": "TRANSFER_TRUNK",
            "nodes": [
                {"id": "MULTI_PASSAGE_1", "name": "환승통로1", "floor": "B1", "type": "TRANSFER_PASSAGE"},
                {"id": "MULTI_PASSAGE_2", "name": "환승통로2", "floor": "B1", "type": "TRANSFER_PASSAGE"},
            ],
            "edges": [],
        },
    )
    line = StationSegment(
        path=Path("multi_line_x.json"),
        data={
            "station_code": "MULTI_X",
            "parent_station_code": "MULTI",
            "line": "LINE_X",
            "segment": "LINE_X",
            "interfaces": [
                {
                    "node_id": "MULTI_CONCOURSE",
                    "connects_to_file": ["multi_transfer_trunk.json"],
                    # 하나의 경계 노드가 여러 환승통로 노드와 연결되는 다자 환승역을
                    # 표현하기 위해 connects_to_node를 리스트로 지정한다.
                    "connects_to_node": ["MULTI_PASSAGE_1", second_passage_id],
                }
            ],
            "nodes": [
                {"id": "MULTI_CONCOURSE", "name": "대합실", "floor": "B1", "type": "CONCOURSE"},
            ],
            "edges": [
                {
                    "id": "MULTI_WALK_CONCOURSE_PASSAGE1",
                    "source": "MULTI_CONCOURSE",
                    "target": "MULTI_PASSAGE_1",
                    "mode": "WALK",
                    "confidence": "CONFIRMED",
                },
            ],
        },
    )
    return trunk, line


def test_validate_interfaces_supports_list_valued_connects_to_node():
    trunk, line = _multi_transfer_segments()

    graph = merge_station_segments([trunk, line])

    assert "MULTI_PASSAGE_1" in graph
    assert "MULTI_PASSAGE_2" in graph


def test_validate_interfaces_raises_when_one_item_in_the_list_is_missing():
    trunk, line = _multi_transfer_segments(second_passage_id="MULTI_PASSAGE_MISSING")

    with pytest.raises(GraphMergeError):
        merge_station_segments([trunk, line])


def test_validate_interfaces_supports_list_valued_node_id():
    line = StationSegment(
        path=Path("multi_line_y.json"),
        data={
            "station_code": "MULTI_Y",
            "parent_station_code": "MULTI",
            "line": "LINE_Y",
            "segment": "LINE_Y",
            "interfaces": [
                {
                    # 한 interface 항목이 여러 로컬 경계 노드를 함께 가리키는 경우도
                    # 지원해야 한다.
                    "node_id": ["MULTI_Y_CONCOURSE_A", "MULTI_Y_CONCOURSE_B"],
                }
            ],
            "nodes": [
                {"id": "MULTI_Y_CONCOURSE_A", "name": "대합실 A", "floor": "B1", "type": "CONCOURSE"},
                {"id": "MULTI_Y_CONCOURSE_B", "name": "대합실 B", "floor": "B1", "type": "CONCOURSE"},
            ],
            "edges": [],
        },
    )

    graph = merge_station_segments([line])

    assert "MULTI_Y_CONCOURSE_A" in graph
    assert "MULTI_Y_CONCOURSE_B" in graph


def test_duplicate_node_id_with_conflicting_floor_raises():
    a_path = SHARED_BOUNDARY_DIR / "shared_line_a_graph.json"
    b_path = SHARED_BOUNDARY_DIR / "shared_line_b_graph.json"

    a_segment = load_segment(a_path)
    conflicting_data = json.loads(json.dumps(a_segment.data))
    # 공유 노드의 층 정보를 일부러 다르게 바꿔, 우연히 id만 겹친
    # 서로 다른 노드로 취급되어 병합이 거부되는지 확인한다.
    for node in conflicting_data["nodes"]:
        if node["id"] == "SHARED_CONCOURSE_B1":
            node["floor"] = "B2"

    conflicting_segment = StationSegment(path=a_path, data=conflicting_data)
    b_segment = load_segment(b_path)

    with pytest.raises(GraphMergeError):
        merge_station_segments([conflicting_segment, b_segment])
