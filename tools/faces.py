# 멤버 피드의 인물 사진마다 원형 틀 자르기 상자를 계산해 faces.json에 쓴다(GitHub Actions가 매시간 실행).
# 얼굴 면적(머리털 끝~턱 끝, 양 볼)을 YuNet 얼굴 검출·랜드마크와 배경 분리로 추정하고, 사용자가 정한 그림대로
# 원 지름의 폭 64.5%·높이 81% 타원 안에 들어가게, 원 가운데에 놓는다. 값은 사진 폭·높이에 대한 비율.
import base64, json, os, sys, urllib.error, urllib.request
import cv2, numpy as np

API = 'https://script.google.com/macros/s/AKfycbwQ1zLyqlhWx-5i-VVdNoP1oInUUhwnRqPiLEOHH3Gw50bw8Gat0yg9bvZ90tz4OpHWyw/exec'
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, 'face_detection_yunet_2023mar.onnx')
OUT = os.path.join(HERE, '..', 'faces.json')
FW, FH, CY = .645, .81, .495  # 사용자 그림: 얼굴 타원 폭 64.5%·높이 81%, 중심 높이 49.5%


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


def hair_top(img, ex, ey, fw, chin):
    # 배경이 단색이면 배경 분리로, 아니거나 머리가 사진 위끝에 닿으면 머리 비율(눈~머리끝 = 눈~턱의 1.2배, 50장 실측 중앙값)로 추정
    h, w = img.shape[:2]
    est = ey - 1.2 * (chin - ey)
    a = img.astype(float)
    k = max(2, w // 50)
    border = np.concatenate([a[:k].reshape(-1, 3), a[:h // 2, :k].reshape(-1, 3), a[:h // 2, -k:].reshape(-1, 3)])
    bg = np.median(border, 0)
    dev = np.sqrt(((border - bg) ** 2).sum(1))
    if np.median(dev) > 18 or np.mean(dev < 45) < .7:
        return est
    x0, x1 = int(max(0, ex - .25 * fw)), int(min(w, ex + .25 * fw))
    fg = (np.sqrt(((a[:, x0:x1] - bg) ** 2).sum(2)) > 45).mean(1)
    y, miss = int(ey), 0
    while y > 0 and miss < max(2, h // 100):
        y -= 1
        miss = miss + 1 if fg[y] < .3 else 0
    if y == 0 and miss == 0:
        return min(0, est)
    # 배경이 아니라 옆머리를 배경으로 잡으면 이마 선에서 멈춘다(눈~머리끝이 눈~턱의 0.8배 미만): 비율로 추정
    return est if ey - (y + miss) < .8 * (chin - ey) else y + miss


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
    eye_x, eye_y = (f[4] + f[6]) / 2, (f[5] + f[7]) / 2
    mouth_y = (f[11] + f[13]) / 2
    # 턱 끝: 입~턱 ≈ 눈~입의 0.55배(50장 실측). YuNet 상자 아래끝과 평균해 흔들림을 줄인다
    chin = (y + fh + mouth_y + .55 * (mouth_y - eye_y)) / 2
    # 머리털 끝: 눈 높이에서 위로, 얼굴 폭 가운데 띠가 배경색과 다른 동안 올라간다
    ht = hair_top(img, eye_x, eye_y, fw, chin)
    # 지름: 얼굴 면적(머리털 끝~턱 끝, 양 볼)이 원의 폭 FW·높이 FH 안에 들어가는 최소 크기, 중심을 원 중심(세로 CY)에
    fh2 = chin - ht
    S = max(fw / FW, fh2 / FH)
    X = eye_x - S / 2
    Y = ht + fh2 / 2 - CY * S
    r = lambda v: round(float(v), 4)
    return {'x': r(X / w), 'y': r(Y / h), 's': r(S / w), 'ht': r(ht / h), 'ch': r(chin / h), 'fw': r(fw / w)}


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
