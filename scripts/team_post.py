# 팀(Ultrav) 계정 Claude용 @friendljs 릴스 '백업' 게시 스크립트.
# 개인 계정 루틴이 매일 릴스를 정해진 시각(PERSONAL_SLOTS)에 1편씩 올린다. 이 스크립트는 개인 쪽이
# 밀렸을 때만(이미 지났어야 할 회차보다 실제 게시 수가 적을 때) 오늘 릴스 1편을 대신 올린다.
#
# 원칙
# - 오늘(KST) 날짜 폴더의 manifest.json에 있고 factcheck=true, skip이 아닌 세트만 게시. 지난 날짜는 절대 안 올림.
# - 중복 방지: @friendljs 최근 게시물 캡션을 API로 읽어 같은 캡션이 이미 있으면 건너뜀(누가 올렸든 감지).
#   개인 쪽 ig_queue.py도 같은 방법으로 팀이 올린 것을 건너뛴다.
# - 한 번 실행에 최대 1편 × 하루 3회(TEAM_HOURS) = 하루 최대 3편, 마지막 게시 뒤 MIN_GAP_MIN분 안에는 안 올림.
# - 개인 게시 시각(정각~:59)과 22시 이후 일괄 게시 시간에는 실행하지 않음.
#
# 필요: 환경 변수 IG_TOKEN, 네트워크 허용 graph.instagram.com · raw.githubusercontent.com
# 사용: python3 scripts/team_post.py status | run [--dry]
import os, sys, json, time, datetime, urllib.request, urllib.parse, urllib.error

API = 'https://graph.instagram.com/v21.0'
RAW = 'https://raw.githubusercontent.com/friendljs-code/insta-media/main'
TOK = os.environ.get('IG_TOKEN', '')
KST = datetime.timezone(datetime.timedelta(hours=9))
PERSONAL_SLOTS = (8, 9, 11, 12, 13, 15, 18, 19, 20, 21)  # 개인 계정 게시 시각(KST, 매시 10분 전후)
TEAM_HOURS = (10, 14, 17)  # 팀 쪽이 돌아도 되는 시각(개인 시각과 겹치지 않음). 한 번에 1편이라 하루 최대 3편이 시각 수로 보장됨
TEAM_DAILY_MAX = 3  # 보조 한도(_posted/team.json은 push가 성공해야 다음 실행에 남음)
MIN_GAP_MIN = 45
LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '_posted', 'team.json')


def now():
    return datetime.datetime.now(KST)


def call(path, params, method='GET'):
    q = urllib.parse.urlencode(dict(params, access_token=TOK))
    url = f'{API}/{path}'
    req = urllib.request.Request(url, data=q.encode(), method='POST') if method == 'POST' else urllib.request.Request(f'{url}?{q}')
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        raise SystemExit(f'API 오류 {e.code}: {e.read().decode()[:500]}')


def key(text):
    # 캡션 비교용: 공백 정리 후 앞 120자
    return ' '.join((text or '').split())[:120]


def recent_media(limit=50):
    r = call('me/media', {'fields': 'caption,timestamp,permalink,media_product_type', 'limit': limit})
    return r.get('data', [])


def manifest(date):
    try:
        with urllib.request.urlopen(f'{RAW}/{date}/manifest.json?t={int(time.time())}', timeout=30) as f:
            return json.load(f)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return []
        raise


def plan():
    t = now()
    date = t.strftime('%Y-%m-%d')
    items = [x for x in manifest(date) if x.get('reel') and x.get('factcheck') and not x.get('skip')]
    media = recent_media()
    on_ig = {key(m.get('caption')): m for m in media}
    posted = [x for x in items if key(x['caption']) in on_ig]
    todo = [x for x in items if key(x['caption']) not in on_ig]
    due = sum(1 for h in PERSONAL_SLOTS if h <= t.hour - 1)  # 1시간 이상 지난 개인 회차 수
    last = max((datetime.datetime.strptime(m['timestamp'], '%Y-%m-%dT%H:%M:%S%z') for m in media if m.get('timestamp')), default=None)
    return dict(t=t, date=date, items=items, posted=posted, todo=todo, due=due, last=last)


def ledger():
    try:
        return json.load(open(LEDGER, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def status():
    p = plan()
    print(f"{p['date']} {p['t']:%H:%M} KST | 오늘 세트 {len(p['items'])} · 게시됨 {len(p['posted'])} · 남음 {len(p['todo'])} · 지금까지 예정 {min(p['due'], len(p['items']))}")
    print('팀 게시(오늘):', ledger().get(p['date'], {}))
    for x in p['todo']:
        print(' 대기', x['set'])


def post_reel(x):
    uid = call('me', {'fields': 'user_id'})['user_id']
    params = {'media_type': 'REELS', 'video_url': f"{RAW}/{x['rel']}/{x['reel']}", 'caption': x['caption']}
    if x.get('cover'):
        params['cover_url'] = f"{RAW}/{x['rel']}/{x['cover']}"
    c = call(f'{uid}/media', params, 'POST')['id']
    for _ in range(60):
        s = call(c, {'fields': 'status_code'}).get('status_code')
        if s == 'FINISHED':
            break
        if s == 'ERROR':
            raise SystemExit(f'컨테이너 {c} 처리 실패')
        time.sleep(10)
    else:
        raise SystemExit('처리 시간 초과')
    r = call(f'{uid}/media_publish', {'creation_id': c}, 'POST')
    return call(r['id'], {'fields': 'permalink'}).get('permalink') or r['id']


def run(dry):
    p = plan()
    t, date = p['t'], p['date']
    if t.hour not in TEAM_HOURS:
        print(f'팀 게시 시각 아님({t.hour}시, 허용 {TEAM_HOURS})'); return
    if not p['todo']:
        print('올릴 릴스 없음(오늘 세트 전부 게시됐거나 manifest 없음)'); return
    if len(p['posted']) >= min(p['due'], len(p['items'])):
        print(f"개인 계정이 일정대로 게시 중(게시 {len(p['posted'])} / 예정 {p['due']}) → 대기"); return
    mine = ledger().get(date, {})
    if len(mine) >= TEAM_DAILY_MAX:
        print(f'팀 하루 한도 {TEAM_DAILY_MAX}편 도달'); return
    if p['last'] and (t - p['last']).total_seconds() < MIN_GAP_MIN * 60:
        print(f"마지막 게시 {p['last'].astimezone(KST):%H:%M} → {MIN_GAP_MIN}분 안 지나 대기"); return
    x = p['todo'][0]
    if dry:
        print('DRY 게시 예정:', x['set'], f"{RAW}/{x['rel']}/{x['reel']}"); return
    # 게시 직전 한 번 더 확인(그 사이 개인 쪽이 올렸을 수 있음)
    if key(x['caption']) in {key(m.get('caption')) for m in recent_media(10)}:
        print('방금 다른 쪽이 게시함 → 건너뜀', x['set']); return
    link = post_reel(x)
    lg = ledger()
    lg.setdefault(date, {})[x['set']] = {'at': now().isoformat(timespec='minutes'), 'link': link}
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    json.dump(lg, open(LEDGER, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('팀 게시 완료', x['set'], link)


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x != '--dry']
    if not TOK:
        raise SystemExit('IG_TOKEN 없음: 클라우드 환경 instagram으로 시작한 세션인지 확인')
    cmd = a[0] if a else 'status'
    status() if cmd == 'status' else run('--dry' in sys.argv)
