# subway_path_finder

지하철 역사 내부(승강기 등 이동 수단 사용 가능 여부를 반영한) 경로 탐색기.

## 배경: 환승역 그래프 병합

역사 내부 그래프는 역별 json 파일로 관리되는데, 환승역은 노선마다
그래프가 분리되어 있다(예: `moran_line8_graph.json`,
`moran_suinbundang_graph.json`). 두 노선을 잇는 방식은 역마다 다르다.

- 별도의 "환승간선" 파일(`moran_transfer_trunk_graph.json`)이 있는 역:
  환승간선 파일의 일부 노드가 노선 파일에 정의된 노드를
  `external: true` + `defined_in`으로 그대로 참조한다.
- 환승간선 파일이 없는 역: 두 노선 파일이 같은 경계 노드(예: 공용 대합실)를
  `external` 표시 없이 동일한 id로 각자 정의하고 있을 수 있다.

이 파일들을 병합하지 않고 따로 로드하면 8호선 승강장 -> 수인분당선
승강장처럼 노선 경계를 넘는 경로는 찾을 수 없다.

`subway_path_finder.graph_merge` 모듈은 같은 역(`parent_station_code`)에
속한 세그먼트 json들을 모두 찾아 하나의 `networkx.DiGraph`로 병합한다.
**환승간선 파일이 있는 역/없는 역, 환승역/비환승역을 호출하는 쪽에서
미리 구분할 필요가 없다** — 어떤 파일들이 있는지 보고 자동으로 연결
방식을 판단한다.

## 사용법

```python
from subway_path_finder import find_station_internal_route

# 환승간선 파일이 있는 역: data/moran 아래 3개 파일(8호선/수인분당선/환승간선)이
# 자동으로 병합되어 노선 간 환승 경로까지 탐색된다.
result = find_station_internal_route(
    data_dir="data",
    parent_station_code="MOR",
    start_node="MOR_L8_PLATFORM_SUJIN",
    end_node="MOR_SB_PLATFORM_YATAP",
)

# 환승간선 파일이 없는 역: 두 노선 파일이 같은 id의 경계 노드를 공유하고
# 있다면, 그 노드를 통해 자동으로 이어져 동일하게 환승 경로를 찾을 수 있다.
result = find_station_internal_route(
    data_dir="data",
    parent_station_code="SHARED",
    start_node="SHARED_A_PLATFORM",
    end_node="SHARED_B_PLATFORM",
)

# 비환승역: 파일이 하나뿐이라도 동일한 함수로 동작한다.
result = find_station_internal_route(
    data_dir="data",
    parent_station_code="SAMPLE",
    start_node="SAMPLE_EXIT_1",
    end_node="SAMPLE_PLATFORM",
)
```

세 경우 모두 `include_transfer_trunk`나 `validate_interfaces`를 직접
지정할 필요가 없다 — 기본값(자동 판단)만으로 동작한다. 디버깅 등으로
환승간선 파일을 의도적으로 빼고 싶을 때만 `include_transfer_trunk=False`를
넘기면 된다.

더 세밀한 제어가 필요하면 `graph_merge`와 `path_finder`를 직접 조합할 수 있다.

```python
from subway_path_finder.graph_merge import build_station_graph_from_directory
from subway_path_finder.path_finder import find_internal_route

graph = build_station_graph_from_directory("data", "MOR")
result = find_internal_route(graph, "MOR_L8_CONCOURSE_B1", "MOR_SB_PLATFORM_TAEPYEONG")
```

## 병합 규칙 요약

- 같은 `parent_station_code`를 가진 세그먼트 파일들을 하나의 그래프로 합친다.
- **`external: true` 노드**는 원본 파일(`defined_in`)에 정의된 노드로
  대체된다. 원본 파일이 병합 대상에 포함되지 않으면 `GraphMergeError`를
  발생시켜 누락을 바로 알 수 있게 한다.
- **같은 id를 여러 파일이 각자 `external` 없이 정의**하고 있으면(환승간선
  파일 없이 두 노선이 경계 노드를 공유하는 경우), 하나의 노드로 합쳐서
  두 노선이 그 노드를 통해 이어지도록 한다. 단 `type`/`floor`처럼 노드의
  정체성을 규정하는 필드가 파일마다 다르면 우연히 id만 겹친 별개의
  노드로 보고 `GraphMergeError`를 발생시킨다. `name` 등 그 외 필드가
  다르면 파일 경로 기준으로 정렬했을 때 가장 앞선 파일의 값을 사용한다.
- 같은 (source, target) 구간에 서로 다른 파일에서 서로 다른 edge가
  정의되어 있으면(단순 중복 참조가 아니라 내용이 다르면) 데이터 충돌로
  간주해 오류를 발생시킨다.
- 노선 파일의 `interfaces` 항목이 참조하는 상대 노드가 병합 대상에 없으면
  기본적으로 오류로 처리한다. 단 병합 대상에 환승간선(TRANSFER_TRUNK)
  세그먼트가 아예 없으면 이 검사를 자동으로 건너뛴다(환승간선 없이
  노선 파일만 병합하는 상황이 정상이기 때문).
- `interfaces`의 `node_id`/`connects_to_node`(그리고 오류 메시지에 쓰이는
  `connects_to_file`)는 문자열 하나뿐 아니라 문자열 리스트도 지원한다.
  한 경계 노드가 여러 노드와 연결되는 3개 이상 노선이 만나는 환승역 등을
  표현할 때 사용하면 된다. 리스트로 주어지면 각 항목이 모두 병합 대상에
  있는지 개별적으로 검증한다.
- 병합 순서(파일 목록 순서)와 무관하게 동일한 그래프가 만들어진다.

### 환승간선 포함 여부는 자동으로 판단된다

`merge_station_segments`/`build_station_graph`/`build_station_graph_from_directory`의
`validate_interfaces` 옵션은 기본값이 `None`(자동)이다. 병합 대상 세그먼트에
환승간선(TRANSFER_TRUNK) 세그먼트가 있으면 엄격하게 검증하고, 없으면
검증을 건너뛴다 — 역마다 환승간선 파일이 있는지 없는지 호출하는 쪽에서
미리 판단해 True/False로 넘겨줄 필요가 없다.

`build_station_graph_from_directory`의 `include_transfer_trunk`(기본
`True`)는 디렉터리에서 파일을 찾을 때 환승간선 파일을 제외하고 싶을
때만 `False`로 넘기면 되는 선택적 오버라이드다. 두 옵션 모두 필요하면
명시적으로 지정해 자동 판단을 덮어쓸 수 있다.

## 개발

```bash
pip install -r requirements.txt pytest
pytest
```

- `data/moran/`: 환승간선 파일이 있는 환승역(모란역, 8호선 ↔ 수인분당선) 샘플.
- `data/sample_shared_boundary/`: 환승간선 파일 없이 두 노선이 경계 노드
  id를 공유하는 환승역 샘플.
- `data/sample_nontransfer/`: 비환승역 샘플.
