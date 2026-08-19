from pathlib import Path

from subway_path_finder.graph_merge import build_station_graph_from_directory
from subway_path_finder.path_finder import find_internal_route
from subway_path_finder.station_router import find_station_internal_route

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_transfer_route_between_lines_succeeds_after_merge():
    """
    모란역: 8호선 승강장 -> 수인분당선 승강장으로 가는, 노선 경계를 넘는 경로.

    병합 전에는 각 노선 json이 분리되어 있어 이 경로를 찾을 수 없었지만,
    환승간선 json까지 함께 병합하면 경로를 찾을 수 있어야 한다.
    """

    graph = build_station_graph_from_directory(DATA_DIR, "MOR")

    result = find_internal_route(
        graph=graph,
        start_node="MOR_L8_CONCOURSE_B1",
        end_node="MOR_SB_PLATFORM_YATAP",
    )

    assert result["status"] == "SUCCESS"
    assert result["node_path"][0] == "MOR_L8_CONCOURSE_B1"
    assert result["node_path"][-1] == "MOR_SB_PLATFORM_YATAP"

    # 경로가 실제로 환승통로 노드를 거쳐가야 한다(노선 경계를 넘는 환승 경로).
    assert "MOR_TRANSFER_PASSAGE_B1" in result["node_path"]

    # steps가 채워져 있어야 한다.
    assert len(result["steps"]) == len(result["node_path"]) - 1


def test_find_station_internal_route_end_to_end_for_transfer_station():
    result = find_station_internal_route(
        data_dir=DATA_DIR,
        parent_station_code="MOR",
        start_node="MOR_L8_EXIT_11",
        end_node="MOR_SB_PLATFORM_TAEPYEONG",
    )

    assert result["status"] == "SUCCESS"
    assert "MOR_TRANSFER_PASSAGE_B1" in result["node_path"]


def test_find_station_internal_route_end_to_end_for_nontransfer_station():
    result = find_station_internal_route(
        data_dir=DATA_DIR,
        parent_station_code="SAMPLE",
        start_node="SAMPLE_EXIT_1",
        end_node="SAMPLE_PLATFORM",
    )

    assert result["status"] == "SUCCESS"
    assert result["node_path"] == [
        "SAMPLE_EXIT_1",
        "SAMPLE_CONCOURSE_B1",
        "SAMPLE_EV_B1",
        "SAMPLE_EV_B2",
        "SAMPLE_PLATFORM",
    ]


def test_blocked_elevator_forces_no_path_to_that_platform():
    result = find_station_internal_route(
        data_dir=DATA_DIR,
        parent_station_code="MOR",
        start_node="MOR_L8_CONCOURSE_B1",
        end_node="MOR_L8_PLATFORM_SUJIN",
        blocked_facility_ids=["2116583"],  # 8호선 수진 방면 엘리베이터 고장
    )

    # 수진 방면 승강장으로 갈 수 있는 유일한 엘리베이터가 막혔으므로
    # 더 이상 경로가 없어야 한다.
    assert result["status"] == "PATH_NOT_FOUND"


def test_find_station_internal_route_without_transfer_trunk_cannot_cross_lines():
    result = find_station_internal_route(
        data_dir=DATA_DIR,
        parent_station_code="MOR",
        start_node="MOR_L8_CONCOURSE_B1",
        end_node="MOR_SB_PLATFORM_YATAP",
        include_transfer_trunk=False,
    )

    # 환승간선 파일을 제외하면 두 노선을 이어줄 방법이 없으므로 경로가 없어야 한다.
    assert result["status"] == "PATH_NOT_FOUND"


def test_find_station_internal_route_without_transfer_trunk_still_works_within_one_line():
    result = find_station_internal_route(
        data_dir=DATA_DIR,
        parent_station_code="MOR",
        start_node="MOR_L8_EXIT_11",
        end_node="MOR_L8_PLATFORM_SUJIN",
        include_transfer_trunk=False,
    )

    # 같은 노선 내부 경로는 환승간선 파일과 무관하게 그대로 동작해야 한다.
    assert result["status"] == "SUCCESS"


def test_find_station_internal_route_across_shared_boundary_node_without_trunk_file():
    """
    환승간선 파일이 없는 역: SHARED_CONCOURSE_B1을 두 노선 파일이 함께
    정의하고 있어, 아무 옵션 없이 호출해도 자동으로 두 노선이 이어져야 한다.
    """

    result = find_station_internal_route(
        data_dir=DATA_DIR,
        parent_station_code="SHARED",
        start_node="SHARED_A_PLATFORM",
        end_node="SHARED_B_PLATFORM",
    )

    assert result["status"] == "SUCCESS"
    assert result["node_path"] == [
        "SHARED_A_PLATFORM",
        "SHARED_CONCOURSE_B1",
        "SHARED_B_PLATFORM",
    ]


def test_elevator_block_on_one_line_does_not_affect_the_other_line():
    result = find_station_internal_route(
        data_dir=DATA_DIR,
        parent_station_code="MOR",
        start_node="MOR_L8_CONCOURSE_B1",
        end_node="MOR_SB_PLATFORM_YATAP",
        blocked_facility_ids=["2116583"],  # 8호선 수진 방면 엘리베이터 고장
    )

    # 8호선 수진 방면 엘리베이터 고장은 수인분당선 야탑 방면 경로와 무관해야 한다.
    assert result["status"] == "SUCCESS"
