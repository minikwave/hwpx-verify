# HWPX 한 칸 변경 검사기

원본과 수정본을 비교해 지정한 표의 한 금액만 바뀌었는지 확인합니다. Python 3.10 이상에서 네트워크나 별도 패키지 없이 실행합니다. 원본은 수정하지 않습니다.

```powershell
py -3 demo.py demo-files
py -3 hwpx_verify.py demo-files/before.hwpx demo-files/after.hwpx --table 1 --row 1 --column 2 --before 1200 --after 1400
py -3 -m unittest discover -v
```

위 예시는 첫 표의 첫 행, 두 번째 열입니다. 표, 행, 열은 1부터 시작합니다. 병합 셀은 좌상단 주소를 사용하세요. 구역은 파일 이름의 숫자이며 기본값은 0입니다. 예제 파일은 검사 전용 최소 구조입니다.

- MATCH(0)는 지정한 변경만 발견했다는 뜻입니다.
- DIFFERENT(1)는 변경 누락이나 다른 변경이 있다는 뜻입니다.
- UNSUPPORTED(2)는 자동 판정이 어려우므로 직접 검토해야 한다는 뜻입니다.

일반 편집기가 XML을 다시 쓰면 화면상 차이가 없어도 DIFFERENT가 나올 수 있습니다. 승인된 수정 외에 그림 파일, 직인 이미지, 병합 정보, 글꼴 정의 등이 바뀌어도 검사를 통과하지 않습니다. 페이지 밀림, 문서 진위와 제출 권한은 별도로 확인하세요. [지원 범위](README.md)

## 금액이 비어 있는 양식

빈 금액 칸에 최초 입력을 허용한 경우에만 `--before` 대신 `--fill-empty`를 지정하세요. 기존 값이나 서식을 바꾸는 데 사용할 수 없습니다. 빈 문단에 단일 `hp:run`이 있는 경우만 지원합니다. [공공기관 양식별 확인 범위](FORMS.md)

## 한글에서 저장한 뒤 차이가 날 때

검사 명령 끝에 `--explain`을 추가하면 `review`에 확인 범위가 표시됩니다. 기존 종료 코드와 판정은 유지됩니다.

- `targetLiteral`은 지정한 좌표의 단일 텍스트가 요청한 금액과 같으면 EXPECTED, 다르면 OTHER, 위치나 텍스트가 모호하면 UNAVAILABLE입니다.
- `targetSectionTextSequenceChanged`는 요청한 수정까지 반영한 가상 문서와 비교해 대상 구역의 순서별 텍스트 노드에 추가 차이가 있는지 보여 줍니다. 판정할 수 없을 때는 null입니다. 글꼴·문단 위치·표 구조나 다른 구역은 이 값만으로 판단할 수 없습니다.
- `additionalChangedParts`에는 의도한 수정 외에 달라진 압축 항목 수가 종류별로 표시됩니다. `documentHeader`에는 글꼴과 서식 정의가 포함될 수 있고 `packageManifest`에는 문서 정보와 리소스 구성이 함께 들어갑니다. `preview`는 미리보기, `embeddedAssets`는 내장 자료입니다.

금액이 EXPECTED여도 전체 판정이 DIFFERENT라면 변경된 항목을 추가 확인해야 합니다. 자동으로 통과시키지 마세요. [한글 재저장 사례](FORMS.md#native-save-check)
