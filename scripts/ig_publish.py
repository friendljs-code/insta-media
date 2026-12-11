# Instagram API(Instagram 로그인)로 @friendljs에 캐러셀·릴스 게시.
# 필요: 환경 변수 IG_TOKEN(클라우드 환경 'instagram'), 이미지·영상은 공개 저장소 friendljs-code/insta-media에 먼저 푸시.
# 이미지는 JPEG만 가능(PNG는 변환해서 올릴 것), 4:5(1080x1350) 권장, 캐러셀 최대 10장.
# 사용:
#   python3 ig_publish.py check
#   python3 ig_publish.py carousel <repo안_폴더 예: 2026-10-25/1> <caption.txt 있는 폴더> [--dry]
#   python3 ig_publish.py reel <repo안_mp4경로 예: 2026-10-25/1/reel.mp4> <caption.txt 있는 폴더> [--dry]
import os, sys, json, time, glob, urllib.request, urllib.parse, urllib.error

API = 'https://graph.instagram.com/v21.0'
RAW = 'https://raw.githubusercontent.com/friendljs-code/insta-media/main'
REPO_DIR = os.environ.get('INSTA_MEDIA_DIR') or next((d for d in ('/home/claude/insta-media', '/home/user/insta-media') if os.path.isdir(d)), '/home/claude/insta-media')
TOK = os.environ.get('IG_TOKEN', '')


def call(path, params, method='POST'):
    q = urllib.parse.urlencode(dict(params, access_token=TOK))
    url = f'{API}/{path}'
    req = urllib.request.Request(url, data=q.encode(), method='POST') if method == 'POST' else urllib.request.Request(f'{url}?{q}')
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        raise SystemExit(f'API 오류 {e.code}: {e.read().decode()[:500]}')


def wait(cid):
    for _ in range(60):
        s = call(cid, {'fields': 'status_code'}, 'GET').get('status_code')
        if s == 'FINISHED':
            return
        if s == 'ERROR':
            raise SystemExit(f'컨테이너 {cid} 처리 실패')
        time.sleep(10)
    raise SystemExit('처리 시간 초과')


def caption(folder):
    return open(f'{folder}/caption.txt', encoding='utf-8').read().split('\n\n[첫 댓글]')[0].strip()[:2200]


def me():
    return call('me', {'fields': 'user_id,username'}, 'GET')


def carousel(rel, cap_folder, dry):
    files = sorted(glob.glob(f'{REPO_DIR}/{rel}/*.jpg'))[:10]
    urls = [f'{RAW}/{rel}/{os.path.basename(f)}' for f in files]
    if len(urls) < 2:
        raise SystemExit('캐러셀은 JPEG 2장 이상 필요')
    if dry:
        print('DRY', len(urls), urls[0], caption(cap_folder)[:80]); return
    uid = me()['user_id']
    kids = [call(f'{uid}/media', {'image_url': u, 'is_carousel_item': 'true'})['id'] for u in urls]
    for k in kids:
        wait(k)
    c = call(f'{uid}/media', {'media_type': 'CAROUSEL', 'children': ','.join(kids), 'caption': caption(cap_folder)})['id']
    wait(c)
    r = call(f'{uid}/media_publish', {'creation_id': c})
    print('게시 완료', r, call(r['id'], {'fields': 'permalink'}, 'GET').get('permalink'))


def reel(rel, cap_folder, dry):
    vurl = f'{RAW}/{rel}'
    if dry:
        print('DRY reel', vurl); return
    uid = me()['user_id']
    c = call(f'{uid}/media', {'media_type': 'REELS', 'video_url': vurl, 'caption': caption(cap_folder)})['id']
    wait(c)
    r = call(f'{uid}/media_publish', {'creation_id': c})
    print('게시 완료', r, call(r['id'], {'fields': 'permalink'}, 'GET').get('permalink'))


if __name__ == '__main__':
    dry = '--dry' in sys.argv
    a = [x for x in sys.argv[1:] if x != '--dry']
    if not TOK:
        raise SystemExit('IG_TOKEN 없음: 클라우드 환경 instagram으로 시작한 세션인지 확인')
    if a[0] == 'check':
        print(me())
    else:
        {'carousel': carousel, 'reel': reel}[a[0]](a[1], a[2], dry)
