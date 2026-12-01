# SC1MapToEngine 작업 안내

스타1 유즈맵 → 분석 기획서 도구. 사용자 설명은 README.md.

## 새 맵을 분석해 달라고 하면

1. `python -m sc1map "maps\<파일>"` 실행 (Bash에서는 `PYTHONIOENCODING=utf-8` 붙이기).
2. `output/<맵>/기획서/01~08`을 읽는다. 특히 05(시스템), 06(트리거 전체), 04(로케이션 역할).
3. `기획서/00 기획 요약.md`(빈 틀)를 채운다. 예시: `output/Marine_Special_Forces_SE/기획서/00 기획 요약.md`.
   - 근거마다 트리거 번호(T)·로케이션 번호(L)를 적는다.
   - 자동 분석이 놓친 것(로케이션 감지 높이, 숫자 의미 등)은 data/*.json으로 확인한다.
   - frontmatter `status:`를 "작성됨 (작성자, 날짜)"로 바꾼다.
   - 다 쓰면 분석을 한 번 더 돌린다 → `기획서/09 한눈에 보기.html`(발표 자료)에 해석 슬라이드가 들어간다. 슬라이드는 00의 `## 제목`(한 줄 요약, 핵심 반복 동작, 진행 흐름 표, 성장, 경제 표, 협동, 규칙 표, 재미/약점, 가져갈 것 표, MakerHub)을 읽으므로 예시와 같은 제목·모양을 지킨다.
4. 분석기가 틀리게 읽은 게 보이면 코드를 고치고 다시 돌린다. 00은 덮어쓰지 않는다.

## 맵에 대해 질문을 받으면

- `sc1map` MCP 도구가 있으면 그것을 씁니다: `map_overview` → `search_map` → `get_trigger`/`get_unit`/`get_location`/`get_system` → 필요하면 `read_doc`.
- MCP가 없으면 명령줄: `python -m sc1map.ask overview`, `... search <낱말>`, `... trigger <번호>`, `... unit <이름>`, `... location <번호>`, `... system <종류>`, `... doc <00~08>`.
- 답에는 근거(T번호, L번호, 문서 이름)를 적습니다. 자동 분석 문서(01~08)는 사실, 00 기획 요약은 해석이라는 걸 구분해서 말합니다.
- 00 기획 요약이 비어 있으면 질문에 답한 뒤 채울지 묻습니다.
- MCP 도구를 고치면 MakerHub 폴더에서 `npm run check:plugin -- D:/Claude/SC1MapToEngine`로 검사합니다.

## 앱

- `python -m sc1map.app` = 브라우저 앱 (`sc1map/app.py` 서버, `sc1map/app.html` 화면 한 장). 127.0.0.1에서만 열고, 표준 라이브러리만 쓴다.
- 질문창은 `query.ask()`를 쓴다. 질문 갈래(INTENTS)를 늘리면 앱·명령줄이 같이 좋아진다.

## 규칙

- 문서는 쉬운 한국어. 스타1 용어(트리거·로케이션 이름, 유닛 원래 이름)는 영어 그대로 둔다.
- 결과 문서는 MakerHub `bible/` 형식(frontmatter `tags:`)을 따른다. MakerHub 틀: `D:\Claude\MakerHub\presets\templates\`.
- `sc1map/`은 표준 라이브러리만 쓴다. `mcp` 패키지는 `plugin/`(MCP 서버)에서만 쓴다.
- 맵 보호 해제 기능은 만들지 않는다.
