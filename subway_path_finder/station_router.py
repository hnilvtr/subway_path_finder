from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional

from .graph_merge import build_station_graph_from_directory
from .path_finder import find_internal_route


def find_station_internal_route(
    data_dir: str | Path,
    parent_station_code: str,
    start_node: str,
    end_node: str,
    blocked_facility_ids: Optional[Iterable[str]] = None,
    *,
    include_transfer_trunk: bool = True,
) -> dict:
    """
    역(parent_station_code) 단위로 필요한 세그먼트 json을 모두 찾아 병합한 뒤
    경로를 탐색하는 end-to-end 진입점.

    환승역(노선별 파일 + 환승간선 파일이 여러 개), 환승간선 파일이 없는
    환승역(노선별 파일만 있고 경계 노드를 id로 공유), 비환승역(단일 파일)
    모두 동일하게 동작한다 — include_transfer_trunk를 직접 정할 필요 없이
    기본 호출만으로 자동으로 처리된다:
        1. data_dir에서 parent_station_code가 일치하는 세그먼트 파일을 찾는다.
        2. 하나의 그래프로 병합한다(환승간선 유무나 경계 노드 공유 여부에
           따라 자동으로 노선 간 연결 여부가 결정된다).
        3. 병합된 그래프에서 start_node -> end_node 경로를 탐색한다.

    include_transfer_trunk=False를 명시하면 환승간선 파일이 실제로 있어도
    제외하고 노선별 파일만 병합한다(디버깅 등으로 의도적으로 뺄 때만 사용).
    """

    graph = build_station_graph_from_directory(
        data_dir,
        parent_station_code,
        include_transfer_trunk=include_transfer_trunk,
    )

    return find_internal_route(
        graph=graph,
        start_node=start_node,
        end_node=end_node,
        blocked_facility_ids=blocked_facility_ids,
    )
