# 멤버 피드의 인물 사진마다 원형 틀 자르기 상자를 계산해 faces.json에 쓴다(GitHub Actions가 매시간 실행).
# 머리 끝: 배경색(가장자리 중앙값)과 다른 영역의 첫 줄. 턱 끝: YuNet 얼굴 상자 아래끝과 눈·입 랜드마크로 추정.
# 상자: 머리 끝~턱 끝이 지름의 80%, 위·아래 여백 각 10%, 가로 중심은 얼굴 중심. 값은 사진 폭·높이에 대한 비율.
import base64, json, os, sys, urllib.error, urllib.request
import cv2, numpy as np

API = 'https://script.google.com/macros/s/AKfycbwQ1zLyqlhWx-5i-VVdNoP1oInUUhwnRqPiLEOHH3Gw50bw8Gat0yg9bvZ90tz4OpHWyw/exec'
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, 'face_detection_yunet_2023mar.onnx')
OUT = os.path.join(HERE, '..', 'faces.json')
TOP, SPAN = .10, .80


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def feed():
    # 웹앱은 302로 일회용 주소를 준다. 자동 따라가기는 404가 나므로 Location을 받아 따로 GET한다
    try:
        urllib.request.build_opener(_NoRedirect).open(API + '?nc=' + str(os.getpid()), timeout=120)
        raise RuntimeError('no redirect')
    except urllib.error.HTTPError as e:
        loc = e.headers['Location']
    return json.load(urllib.request.urlopen(loc, timeout=120))


def head_top(img):
    h, w = img.shape[:2]
    a = img.astype(float)
    t = 0
    while t < h - 1 and a[t].mean() < 40 and a[t].std() < 20:
        t += 1
    border = np.concatenate([a[t:t + 2].reshape(-1, 3), a[t:t + (h - t) // 2, :2].reshape(-1, 3), a[t:t + (h - t) // 2, -2:].reshape(-1, 3)])
    bg = np.median(border, 0)
    fg = np.sqrt(((a - bg) ** 2).sum(2)) > 45
    fg[:t] = False
    rows = np.where(fg.sum(1) > .06 * w)[0]
    return (int(rows[0]) if len(rows) else t), t


def box(img, det):
    h, w = img.shape[:2]
    s = max(1, 480 / max(h, w))
    big = cv2.resize(img, (round(w * s), round(h * s)))
    det.setInputSize((big.shape[1], big.shape[0]))
    _, faces = det.detect(big)
    if faces is None or not len(faces):
        return None
    f = max(faces, key=lambda r: r[2] * r[3]) / s
    x, y, fw, fh = f[:4]
    eye_y = (f[5] + f[7]) / 2
    mouth_y = (f[11] + f[13]) / 2
    # 턱 끝: 입~턱 ≈ 눈~입의 0.55배(50장 실측). YuNet 상자 아래끝과 평균해 흔들림을 줄인다
    chin = (y + fh + mouth_y + .55 * (mouth_y - eye_y)) / 2
    top, bar = head_top(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    top = min(top, y)
    S = (chin - top) / SPAN
    cx = x + fw / 2
    r = lambda v: round(float(v), 4)
    return {'x': r((cx - S / 2) / w), 'y': r((top - TOP * S) / h), 's': r(S / w), 'ht': r(top / h), 'ch': r(chin / h)}


def main():
    # 경로에 한글이 있으면 OpenCV가 파일을 못 열어 바이트로 넘긴다
    det = cv2.FaceDetectorYN.create('onnx', np.fromfile(MODEL, np.uint8), np.array([], np.uint8), (320, 320), .6, .3, 5000)
    old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    out = {}
    for m in feed()['members']:
        p = m.get('photo') or ''
        if not p.startswith('data:image'):
            continue
        key = p[-24:]
        if key in old:
            out[key] = old[key]
            continue
        img = cv2.imdecode(np.frombuffer(base64.b64decode(p.split(',', 1)[1]), np.uint8), cv2.IMREAD_COLOR)
        b = box(img, det) if img is not None else None
        if b:
            b['en'] = m.get('en', '')
            out[key] = b
        print(m.get('en'), b, file=sys.stderr)
    if out != old:
        json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
        print('updated', len(out))
    else:
        print('unchanged', len(out))


if __name__ == '__main__':
    main()
