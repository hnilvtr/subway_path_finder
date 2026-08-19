# subway_path_finder

지하철 역사 내부(승강기 등 이동 수단 사용 가능 여부를 반영한) 경로 탐색기.

## 배경: 환승역 그래프 병합

역사 내부 그래프는 역별 json 파일로 관리되는데, 환승역은 노선마다
그래프가 분리되어 있고(예: `moran_line8_graph.json`,
`moran_suinbundang_graph.json`), 두 노선을 잇는 환승통로는
별도의 "환승간선" 파일(`moran_transfer_trunk_graph.json`)로 관리된다.

각 노선 파일과 환승간선 파일은 `parent_station_code`(예: `MOR`)로 서로
연결되어 있으며, 환승간선 파일의 일부 노드는 노선 파일에 정의된 노드를
`external: true` + `defined_in`으로 그대로 참조한다. 이 파일들을 병합하지
않고 따로 로드하면 8호선 승강장 -> 수인분당선 승강장처럼 노선 경계를 넘는
경로는 찾을 수 없다.

`subway_path_finder.graph_merge` 모듈은 같은 역에 속한 세그먼트 json들을
찾아 경계 노드 기준으로 하나의 `networkx.DiGraph`로 병합한다. 환승역
(세그먼트 여러 개)과 비환승역(세그먼트 1개) 모두 동일한 함수로 처리된다.

## 사용법

```python
from subway_path_finder import find_station_internal_route

# 환승역: data/moran 아래 3개 파일(8호선/수인분당선/환승간선)이 자동으로 병합된다.
result = find_station_internal_route(
    data_dir="data",
    parent_station_code="MOR",
    start_node="MOR_L8_PLATFORM_SUJIN",
    end_node="MOR_SB_PLATFORM_YATAP",
)

# 비환승역: 파일이 하나뿐이라도 동일한 함수로 동작한다.
result = find_station_internal_route(
    data_dir="data",
    parent_station_code="SAMPLE",
    start_node="SAMPLE_EXIT_1",
    end_node="SAMPLE_PLATFORM",
)

# 환승간선 파일 없이 노선별 파일만 병합하고 싶으면 include_transfer_trunk=False.
# 이 경우 두 노선의 노드는 하나의 그래프 안에 함께 담기지만 서로 연결되지는
# 않으므로(interfaces 검증도 건너뜀), 노선 간 환승 경로는 탐색할 수 없다.
result = find_station_internal_route(
    data_dir="data",
    parent_station_code="MOR",
    start_node="MOR_L8_EXIT_11",
    end_node="MOR_L8_PLATFORM_SUJIN",
    include_transfer_trunk=False,
)
```

더 세밀한 제어가 필요하면 `graph_merge`와 `path_finder`를 직접 조합할 수 있다.

```python
from subway_path_finder.graph_merge import build_station_graph_from_directory
from subway_path_finder.path_finder import find_internal_route

graph = build_station_graph_from_directory("data", "MOR")
result = find_internal_route(graph, "MOR_L8_CONCOURSE_B1", "MOR_SB_PLATFORM_TAEPYEONG")
```

## 병합 규칙 요약

- 같은 `parent_station_code`를 가진 세그먼트 파일들을 하나의 그래프로 합친다.
- `external: true` 노드는 원본 파일(`defined_in`)에 정의된 노드로 대체된다.
  원본 파일이 병합 대상에 포함되지 않으면(예: 환승간선 파일 누락인데
  `include_transfer_trunk`/`validate_interfaces`를 끄지 않은 경우)
  `GraphMergeError`를 발생시켜 누락을 바로 알 수 있게 한다.
- 노선 파일의 `interfaces` 항목이 참조하는 상대 노드가 병합 대상에 없으면
  기본적으로 동일하게 오류로 처리한다.
- 서로 다른 파일에서 같은 노드 id를 각각 실제로 정의(둘 다 `external`이 아님)
  하거나, 같은 (source, target) 구간에 서로 다른 edge가 정의되어 있으면
  데이터 충돌로 간주해 오류를 발생시킨다.
- 병합 순서(파일 목록 순서)와 무관하게 동일한 그래프가 만들어진다.

### 환승간선 포함 여부 선택

환승역 병합은 두 가지 방식을 모두 지원한다.

- `include_transfer_trunk=True`(기본값): 노선별 파일 + 환승간선 파일을 모두
  병합한다. 경계 노드가 이어져 노선 간 환승 경로까지 탐색할 수 있다.
  이때 `interfaces`가 참조하는 상대 노드가 없으면 오류를 발생시킨다
  (환승간선 파일 누락을 놓치지 않기 위함).
- `include_transfer_trunk=False`: 환승간선 파일은 아예 찾아오지 않고
  노선별 파일만 병합한다(내부적으로 `validate_interfaces=False`가 함께
  적용되어, 환승간선 쪽을 가리키는 `interfaces` 참조가 없어도 오류를
  내지 않는다). 결과 그래프에는 두 노선의 노드/edge가 모두 담기지만
  서로 연결되어 있지 않으므로 노선 간 환승 경로는 찾을 수 없고, 각
  노선 내부 경로 탐색에는 영향이 없다.

`build_station_graph`/`build_station_graph_from_directory`에도 동일한
옵션(`validate_interfaces`, `include_transfer_trunk`)이 있어 더 세밀하게
제어할 수 있다.

## 개발

```bash
pip install -r requirements.txt pytest
pytest
```

`data/moran/`에 모란역(8호선 ↔ 수인분당선) 샘플 데이터가,
`data/sample_nontransfer/`에 비환승역 샘플 데이터가 있다.
