# HWPX 한 칸 변경 검사기

원본과 수정본을 비교해 지정한 표의 한 금액만 바뀌었는지 확인합니다. Python 3.10 이상에서 네트워크나 별도 패키지 없이 실행합니다. 원본은 수정하지 않습니다.

[v0.6.0 설치 파일과 체크섬](https://github.com/minikwave/hwpx-verify/releases/tag/v0.6.0)을 내려받으세요. 설치본에 `hwpx-verify`, `hwpx-inventory`, `hwpx-render` 세 명령이 포함됩니다. 그림 배치 검사는 `hwpx-inventory 원본.hwpx 수정본.hwpx`로 실행합니다.

PowerShell에서 `Get-FileHash .\hwpx_verify-0.6.0-py3-none-any.whl -Algorithm SHA256` 결과와 `SHA256SUMS.txt`의 같은 파일명 옆 값을 대조한 뒤 설치하세요. 예제 생성기와 테스트는 소스 압축 파일에 있습니다. 실제 문서와 결과 보고서는 로컬에 보관하세요.

```powershell
py -3 demo.py demo-files
py -3 hwpx_verify.py --locate demo-files/before.hwpx --before 1200 --ko
py -3 hwpx_verify.py demo-files/before.hwpx demo-files/after.hwpx --table 1 --row 1 --column 2 --before 1200 --after 1400
py -3 -m unittest discover -v
```

위 예시는 첫 표의 첫 행, 두 번째 열입니다. 표, 행, 열은 1부터 시작합니다. 병합 셀은 좌상단 주소를 사용하세요. 구역은 파일 이름의 숫자이며 기본값은 0입니다. 예제 파일은 검사 전용 최소 구조입니다.

- MATCH(0)는 지정한 변경만 발견했다는 뜻입니다.
- DIFFERENT(1)는 변경 누락이나 다른 변경이 있다는 뜻입니다.
- UNSUPPORTED(2)는 자동 판정이 어려우므로 직접 검토해야 한다는 뜻입니다.

일반 편집기가 XML을 다시 쓰면 화면상 차이가 없어도 DIFFERENT가 나올 수 있습니다. 승인된 수정 외에 그림 파일, 직인 이미지, 병합 정보, 글꼴 정의 등이 바뀌어도 검사를 통과하지 않습니다. 페이지 밀림, 문서 진위와 제출 권한은 별도로 확인하세요. [지원 범위](README.md)

## 금액 칸을 어디서 찾나요?

예제의 첫째 열과 둘째 열에는 모두 1200이 있습니다. 위 두 번째 명령은 두 위치를 모두 보여 줍니다. 문서의 항목 이름과 승인된 변경 지시를 보고 둘째 열을 선택하는 예제입니다. 연도나 일련번호도 숫자 후보에 포함될 수 있습니다.

```powershell
py -3 hwpx_verify.py --locate 원본.hwpx --ko
py -3 hwpx_verify.py --locate 원본.hwpx --section 0 --table 6 --fill-empty --ko
py -3 hwpx_verify.py 원본.hwpx 수정본.hwpx --section 0 --table 6 --row 4 --column 5 --fill-empty --after 1,200 --explain --ko
```

마지막 예제는 서초구 양식의 보조금 열에 처음 입력한 상황입니다. 다른 양식에서는 주소와 금액을 확인한 뒤 바꾸세요. 기존 금액을 찾을 때는 `--before 1,200`처럼 쉼표와 원 표기를 원본과 똑같이 적으세요. 보호된 칸과 나뉜 숫자는 후보에서 빠집니다. 후보가 없을 때는 원본의 표 구성과 필터를 확인하세요.

위치 찾기는 기본적으로 모든 구역을 검색합니다. 결과에는 원문, 금액, 파일 이름, 문서 해시를 싣지 않습니다. 위치와 후보 수로도 문서 구조가 드러날 수 있으며 입력한 명령은 셸 기록에 남을 수 있습니다. 민감한 숫자는 검색 조건에서 빼세요.

자동화에서는 `--ko`를 빼고 JSON을 읽으세요. 위치 검색의 성공(LOCATED, 종료 0)은 위치를 찾았다는 뜻입니다. 두 파일의 변경 검사를 통과하려면 종료 0, 스키마 `hwpx-verify/v1`, 상태 MATCH를 모두 확인하세요.

## 설치해서 반복 사용하기

필요한 경우 가상환경을 활성화한 뒤 받은 휠 파일이 있는 폴더에서 다음을 실행하세요. 이 방식은 패키지 저장소에 접속하지 않습니다.

```powershell
python -m pip install --no-index --no-deps .\hwpx_verify-0.6.0-py3-none-any.whl
hwpx-inventory --help
hwpx-render --help
hwpx-verify --version
hwpx-verify --locate 원본.hwpx --ko
```

설치 후에는 어느 폴더에서나 `hwpx-verify` 또는 `python -m hwpx_verify`로 실행할 수 있습니다. 소스 파일 하나로 직접 실행해도 같습니다.

## 금액이 비어 있는 양식

빈 금액 칸에 최초 입력을 허용한 경우에만 `--before` 대신 `--fill-empty`를 지정하세요. 기존 값이나 서식을 바꾸는 데 사용할 수 없습니다. 빈 문단에 단일 `hp:run`이 있는 경우만 지원합니다. [공공기관 양식별 확인 범위](FORMS.md)

## 한글에서 저장한 뒤 차이가 날 때

검사 명령 끝에 `--explain`을 추가하면 `review`에 확인 범위가 표시됩니다. 기존 종료 코드와 판정은 유지됩니다.

- `targetLiteral`은 지정한 좌표의 단일 텍스트가 요청한 금액과 같으면 EXPECTED, 다르면 OTHER, 위치나 텍스트가 모호하면 UNAVAILABLE입니다.
- `targetSectionTextSequenceChanged`는 요청한 수정까지 반영한 가상 문서와 비교해 대상 구역의 순서별 텍스트 노드에 추가 차이가 있는지 보여 줍니다. 판정할 수 없을 때는 null입니다. 글꼴·문단 위치·표 구조나 다른 구역은 이 값만으로 판단할 수 없습니다.
- `additionalChangedParts`에는 의도한 수정 외에 달라진 압축 항목 수가 종류별로 표시됩니다. `documentHeader`에는 글꼴과 서식 정의가 포함될 수 있고 `packageManifest`에는 문서 정보와 리소스 구성이 함께 들어갑니다. `preview`는 미리보기, `embeddedAssets`는 내장 자료입니다.

금액이 EXPECTED여도 전체 판정이 DIFFERENT라면 변경된 항목을 추가 확인해야 합니다. 자동으로 통과시키지 마세요. [한글 재저장 사례](FORMS.md#native-save-check)

## 재저장한 파일 비교

비교 명령에 `--explain --html 변경지도.html`을 추가합니다. 기존 파일은 덮어쓰지 않습니다. 요청한 변경을 반영한 예상본과 비교하고, 달라진 셀의 행·열과 텍스트·병합·크기·문단 속성, 미리보기와 내장 자료 등 항목별 차이를 표시합니다. 결과에 원문·금액·파일명은 담지 않지만 좌표로 문서 구조가 드러날 수 있습니다.

지도는 관련 좌표만 표시합니다. 표가 추가되거나 좌표가 모호한 경우, 120개 위치 또는 분석량 한도에 도달한 경우 일부 위치를 확정하지 못했다고 표시합니다. 표 밖의 변경과 인쇄 화면은 별도로 확인합니다. 재저장으로 생긴 듯한 차이도 자동 승인하지 않습니다. 변경 주체나 시점은 알 수 없습니다.


## 실제 인쇄 화면 비교 (0.4.0)

한글에서 원본과 사본을 같은 글꼴·인쇄 설정으로 각각 PDF로 출력합니다.
설치본을 쓰는 환경에서는 `python -m pip install "Pillow>=10"`, 소스 폴더에서는 `python -m pip install ".[render]"`로 Pillow를 설치하고 Poppler의 `pdfinfo`와 `pdftoppm`을 PATH에 추가합니다.
새 폴더 이름을 지정하세요.

```
hwpx-render 원본.hwpx 사본.hwpx 원본.pdf 사본.pdf 비공개검토
```

`review.html`에서 주황색 위치와 확대 화면을 확인합니다. `changes.json`에는 네 파일의 SHA-256과 변경된 쪽의 전체 이미지가 담깁니다. **두 파일에는 문서 내용이 포함됩니다. 외부에 공개하지 마세요.**
긴 변 1600픽셀에서 같은 쪽 번호끼리 비교합니다. 32픽셀 타일로 인접한 변화를 묶고 한 쪽에서 64개를 넘으면 하나의 큰 범위로 표시합니다. 확대는 처음 12개까지만 제공합니다. 쪽 추가·삭제·크기 변화는 전체 쪽을 확인하세요.
파일당 64MiB, PDF당 40쪽, 변경 12쪽, JSON 16MiB까지 지원합니다. 출력 파일과 HWPX의 실제 대응은 사용자가 확인합니다. 구조 검사, 내용 판단, 직인 진위 확인과 제출 승인은 별도입니다.

## 여러 양식의 표와 그림 확인

`hwpx-inventory 원본.hwpx 사본.hwpx --out inventory.json`으로 최대 30개를 입력 순서대로 점검합니다. 설치 전에는 `python -B hwpx_inventory.py`로 실행합니다. 결과에는 파일명과 본문을 제외하며, 각 문서는 1번부터 입력 순번으로 구분합니다. 해시로 문서를 식별할 수 있으므로 결과도 비공개로 보관하세요.

병합 셀 겹침·빈칸·영역 초과, 그림 파일과 문서 참조 누락을 확인합니다. 직접 확인이 필요한 문서가 있어도 나머지를 계속 검사하며 종료 코드 1을 반환합니다. 기존 출력 파일은 덮어쓰지 않습니다. 표 구조·그림 목록이 같아도 글꼴이나 도형 위치, 인쇄 화면은 달라질 수 있습니다. 원문 대조와 화면 검수는 별도로 진행하세요.

## 그림·도형 배치 검사 0.6.0

`python demo.py demo-files`로 예제를 만든 뒤 `hwpx-inventory demo-files/left.hwpx demo-files/right.hwpx`를 실행하세요. 같은 그림을 병합 셀로 옮기면 표와 미디어 해시는 그대로이고 `firstPlacementDifference.kind`에 `anchor`가 표시됩니다.

`hwpx-inventory 원본.hwpx 수정본.hwpx --out inventory.json`을 실행하면 표 구조와 그림 목록 외에 배치 속성 해시 `placementSha256`가 추가됩니다. 이전 보고서에 이 필드가 없으면 배치 비교는 미확인입니다.

첫 파일을 기준으로 그림·도형 순서에서 최초로 다른 항목을 `firstPlacementDifference`에 표시합니다. 첫 파일을 열 수 없으면 임의로 기준을 바꾸지 않습니다. 구역 번호는 0부터, 그림·도형 순번과 표·행·열은 1부터입니다. 바깥 칸부터 안쪽 칸까지 표시하고 병합 칸은 왼쪽 위 좌표를 씁니다.

- anchor는 구역이나 표의 셀 경로가 다를 때 표시합니다.
- geometry는 그림의 위치·크기·회전·뒤집기 등 검사한 속성이 다를 때 표시합니다.
- sequence는 같은 순번의 종류가 다르거나 한쪽의 항목이 끝난 경우입니다.

같은 순번끼리 대조하므로 그림이 추가되거나 삭제되면 이후 항목의 대응이 달라질 수 있습니다. 본문 흐름, 실제 쪽에서의 위치, 그림 채우기, 직인 진위는 별도로 확인하세요. 보고서에 구조 정보와 해시가 있으므로 비공개로 보관하세요.
