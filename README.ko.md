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
