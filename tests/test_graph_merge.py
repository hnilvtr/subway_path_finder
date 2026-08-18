from pathlib import Path

import pytest

from subway_path_finder.graph_merge import (
    GraphMergeError,
    build_station_graph,
    build_station_graph_from_directory,
    find_station_segment_files,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MORAN_DIR = DATA_DIR / "moran"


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


def test_merge_raises_when_transfer_trunk_file_is_missing():
    line8_path = MORAN_DIR / "moran_line8_graph.json"
    suinbundang_path = MORAN_DIR / "moran_suinbundang_graph.json"

    # 환승간선 파일 없이 노선 파일만 넘기면, interface가 참조하는
    # 환승통로 노드가 없으므로 병합이 실패해야 한다.
    with pytest.raises(GraphMergeError):
        build_station_graph([line8_path, suinbundang_path])


def test_merge_raises_for_unknown_parent_station_code():
    with pytest.raises(GraphMergeError):
        build_station_graph_from_directory(DATA_DIR, "NOT_A_REAL_STATION")
