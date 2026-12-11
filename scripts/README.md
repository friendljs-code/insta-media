# 인스타 @friendljs 게시 스크립트

- `ig_publish.py`: Instagram API 기본 호출(토큰은 환경 변수 `IG_TOKEN`에서만 읽음, 파일에 비밀값 없음).
- `team_post.py`: 팀(Ultrav) 계정 Claude용 **백업** 릴스 게시. 개인 계정 루틴이 밀렸을 때만 오늘 릴스 1편을 대신 올림.

## team_post.py 동작
- 대상: 오늘(KST) 폴더의 `manifest.json` 중 `factcheck: true`, `skip: false`인 릴스만. 지난 날짜는 올리지 않음.
- 중복 방지: @friendljs 최근 게시물 캡션과 비교해 이미 올라간 것은 건너뜀(개인 쪽 스크립트도 같은 방식으로 팀 게시분을 건너뜀). 게시 직전에 한 번 더 확인.
- 시간: 10·14·17시(KST)에만 실행(한 번에 1편이므로 하루 최대 3편이 실행 횟수로 보장됨). 개인 게시 시각 8·9·11·12·13·15·18·19·20·21시와 22시 이후 일괄 게시와 겹치지 않음.
- 양: 한 번에 1편, 마지막 게시 뒤 45분 이내면 대기. 개인 쪽이 일정대로 올리고 있으면 아무것도 안 함.
- 기록: `_posted/team.json`(날짜 → 세트 → 시각·링크).

## 필요 설정(팀 클라우드 환경)
- 환경 변수 `IG_TOKEN`
- 네트워크 허용: `graph.instagram.com`, `raw.githubusercontent.com`, `github.com`

## 명령
```
python3 scripts/team_post.py status      # 오늘 현황
python3 scripts/team_post.py run --dry   # 게시 없이 판단만
python3 scripts/team_post.py run         # 필요하면 1편 게시
```
