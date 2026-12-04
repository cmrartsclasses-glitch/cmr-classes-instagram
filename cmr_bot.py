from __future__ import annotations
import argparse, datetime as dt, json, os, re, subprocess, sys, time
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
load_dotenv(ROOT / '.env')
TZ = ZoneInfo(os.getenv('TIMEZONE', 'Asia/Kolkata'))
TODAY = dt.datetime.now(TZ).date().isoformat()
LOG_PATH = ROOT / 'logs' / 'history.json'
STATE_PATH = ROOT / 'logs' / 'state.json'


def read_json(path, default):
    if not path.exists(): return default
    return json.loads(path.read_text(encoding='utf-8'))

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)

def log_event(status, **kwargs):
    rows = read_json(LOG_PATH, [])
    rows.append({'date': TODAY, 'status': status, 'timestamp': dt.datetime.now(TZ).isoformat(), **kwargs})
    write_json(LOG_PATH, rows)

def ollama_chat(prompt: str) -> str:
    url = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/') + '/api/chat'
    model = os.getenv('OLLAMA_MODEL', 'qwen3:4b')
    payload = {
        'model': model,
        'stream': False,
        'format': 'json',
        'messages': [
            {'role': 'system', 'content': 'You are the educational content editor for CMR CLASSES in Delhi, India. Return valid JSON only. Do not invent current affairs, dates, statistics, quotations, exam announcements, or claims. Use evergreen school-level knowledge only. If uncertain, choose a safer basic concept. Keep Hindi simple and natural. Never claim guaranteed marks or results.'},
            {'role': 'user', 'content': prompt}
        ],
        'options': {'temperature': 0.45, 'num_ctx': 4096}
    }
    try:
        r = requests.post(url, json=payload, timeout=(10, 240))
        r.raise_for_status()
        content = r.json()['message']['content']
    except requests.RequestException as e:
        raise RuntimeError(f'Ollama unavailable. Start Ollama and check model {model}. Details: {e}')
    # tolerate models that wrap JSON in markdown fences
    content = re.sub(r'^```(?:json)?\s*|\s*```$', '', content.strip(), flags=re.I)
    try: return json.loads(content)
    except json.JSONDecodeError as e: raise RuntimeError(f'Model did not return valid JSON: {e}; output={content[:500]}')

def choose_topic():
    topics = read_json(ROOT / 'data' / 'topics.json', [])
    if not topics: raise RuntimeError('No topic seeds found in data/topics.json')
    history = read_json(LOG_PATH, [])
    used = {x.get('topic_key') for x in history if x.get('topic_key')}
    available = [x for x in topics if x['seed'] not in used]
    # Rotate only after the complete topic bank has been used; keep a 45-day duplicate window.
    if not available:
        cutoff = (dt.date.fromisoformat(TODAY) - dt.timedelta(days=45)).isoformat()
        recent = {x.get('topic_key') for x in history if x.get('date','') >= cutoff}
        available = [x for x in topics if x['seed'] not in recent] or topics
    idx = (dt.date.fromisoformat(TODAY).toordinal() * 7) % len(available)
    return available[idx]

def generate_post():
    topic = choose_topic()
    prompt = f'''Create ONE Instagram educational square-post content package for CMR CLASSES.
Topic category: {topic['category']}
Topic seed: {topic['seed']}
Target: {topic['level']}
Date: {TODAY}

Return exactly this JSON structure:
{{"topic":"short category label","topic_key":"short unique concept label","title":"short engaging headline, max 9 words","subtitle":"one-line explanation, max 16 words","points":["fact or step 1","fact or step 2","fact or step 3"],"quiz":"one short question","answer":"short correct answer","caption_hinglish":"caption in simple Hindi/Hinglish, 60-100 words","hashtags":["#CMRClasses","#..."],"language":"Hindi/Hinglish"}}

Rules: Keep each point under 16 words. Use accurate, evergreen syllabus knowledge only. No breaking/current affairs. Avoid statistics unless universally established. The quiz answer must be supported by the points. No invented sources or fake claims. Do not repeat the exact wording of prior post if any.''' 
    post = ollama_chat(prompt)
    required = ['topic','topic_key','title','subtitle','points','quiz','answer','caption_hinglish','hashtags']
    if not all(k in post for k in required): raise RuntimeError('Generated post is missing required fields.')
    if not isinstance(post['points'], list) or len(post['points']) != 3: raise RuntimeError('Expected exactly three learning points.')
    post['points'] = [str(x).strip()[:130] for x in post['points']]
    post['hashtags'] = [str(x).strip().replace(' ', '') for x in post['hashtags'][:10]]
    if '#CMRClasses' not in post['hashtags']: post['hashtags'].insert(0, '#CMRClasses')
    post['date'] = TODAY
    post['topic_key'] = topic['seed']  # stable seed key for duplicate avoidance
    post['category'] = topic['category']
    post['target'] = topic['level']
    # Ask the same local model to critique the factual clarity and internal consistency.
    check = ollama_chat('Review this educational Instagram post for internal contradictions, obvious factual errors, unsupported current claims, and quiz-answer mismatch. If safe, return {"approved":true,"reason":"..."}. If not safe, return {"approved":false,"reason":"..."}. Be conservative. JSON only.\nPOST:\n' + json.dumps(post, ensure_ascii=False))
    if check.get('approved') is not True:
        raise RuntimeError('Local content safety review rejected the post: ' + str(check.get('reason', 'No reason provided')))
    post['local_review'] = check.get('reason', 'Passed local consistency review; not an independent fact-check.')
    return post

def get_font(size, bold=False):
    candidates = []
    if os.name == 'nt':
        candidates += [r'C:\Windows\Fonts\arialbd.ttf' if bold else r'C:\Windows\Fonts\arial.ttf', r'C:\Windows\Fonts\mangal.ttf']
    candidates += ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
    for candidate in candidates:
        if Path(candidate).exists():
            try: return ImageFont.truetype(candidate, size)
            except Exception: pass
    return ImageFont.load_default()

def wrap_text(draw, text, font, max_width):
    words = str(text).split()
    lines, line = [], ''
    for word in words:
        trial = (line + ' ' + word).strip()
        if draw.textlength(trial, font=font) <= max_width: line = trial
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines or ['']

def render(post, out_path):
    brand = read_json(ROOT / 'brand.json', {})
    c = brand.get('colors', {})
    navy, deep, gold, white, muted = (c.get('navy','#10264D'), c.get('deep_navy','#08172F'), c.get('gold','#F2B93B'), c.get('white','#FFFFFF'), c.get('muted','#DCE5F2'))
    im = Image.new('RGB', (1080,1080), deep)
    d = ImageDraw.Draw(im)
    # subtle geometric backdrop
    d.rounded_rectangle((28,28,1052,1052), radius=34, outline='#29446F', width=3)
    d.rounded_rectangle((52,52,1028,1028), radius=28, fill=navy)
    d.rectangle((52,52,1028,66), fill=gold)
    # Preserve original logo bytes/appearance: no crop, recolor, mask, or redraw.
    logo = Image.open(ROOT / brand.get('logo_path','assets/logo.png')).convert('RGBA')
    logo.thumbnail((190,145), Image.Resampling.LANCZOS)
    lx = (1080-logo.width)//2
    im.paste(logo, (lx,82), logo if logo.mode == 'RGBA' else None)
    d = ImageDraw.Draw(im)
    label_font = get_font(26, True)
    d.text((540,255), post['topic'].upper(), font=label_font, fill=gold, anchor='mm')
    title_font = get_font(49, True)
    title_lines = wrap_text(d, post['title'], title_font, 890)
    y = 305
    for line in title_lines[:2]:
        d.text((540,y), line, font=title_font, fill=white, anchor='mm'); y += 60
    sub_font = get_font(25)
    for line in wrap_text(d, post['subtitle'], sub_font, 870)[:2]:
        d.text((540,y+5), line, font=sub_font, fill=muted, anchor='mm'); y += 37
    box_top = max(455, y+20)
    for i, point in enumerate(post['points']):
        top = box_top + i*126
        d.rounded_rectangle((95,top,985,top+104), radius=20, fill='#1C3A68', outline='#355783', width=2)
        d.ellipse((118,top+31,160,top+73), fill=gold)
        d.text((139,top+52), str(i+1), font=get_font(23,True), fill=deep, anchor='mm')
        pf = get_font(26, True)
        lines = wrap_text(d, point, pf, 770)
        yy = top+52-(len(lines)-1)*16
        for line in lines[:2]: d.text((185,yy), line, font=pf, fill=white, anchor='lm'); yy += 34
    qtop = box_top + 3*126 + 8
    d.rounded_rectangle((95,qtop,985,qtop+90), radius=18, fill='#F2B93B')
    qf = get_font(23, True)
    qlines = wrap_text(d, 'QUIZ: ' + post['quiz'], qf, 830)
    qy = qtop+45-(len(qlines)-1)*14
    for line in qlines[:2]: d.text((540,qy), line, font=qf, fill=deep, anchor='mm'); qy += 30
    d.text((540,1000), 'SAVE  •  SHARE  •  LEARN WITH CMR CLASSES', font=get_font(19,True), fill=white, anchor='mm')
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, 'JPEG', quality=94, optimize=True)

def caption(post):
    hashtags = ' '.join(post.get('hashtags', [])[:10])
    return f"{post['title']}\n\n{post['caption_hinglish']}\n\n📝 Quiz: {post['quiz']}\nApna answer comments mein likhein.\n\n{hashtags}"

def publish(image_url, post):
    token = os.getenv('IG_TOKEN','').strip()
    user_id = os.getenv('IG_USER_ID','').strip()
    version = os.getenv('IG_API_VERSION','').strip()
    if not token or token.startswith('PASTE_') or not user_id or user_id.startswith('PASTE_') or not version or 'X' in version:
        raise RuntimeError('Set IG_TOKEN, IG_USER_ID and a supported IG_API_VERSION in your local .env first.')
    base = f'https://graph.instagram.com/{version}'
    s = requests.Session()
    def call(method, path, **kwargs):
        kwargs['params'] = {**kwargs.get('params', {}), 'access_token': token} if method == 'GET' else kwargs.get('params', {})
        if method != 'GET': kwargs['data'] = {**kwargs.get('data', {}), 'access_token': token}
        r = s.request(method, f'{base}/{path.lstrip("/")}', timeout=60, **kwargs)
        if not r.ok: raise RuntimeError(f'Meta API error {r.status_code}: {r.text[:700]}')
        return r.json()
    container = call('POST', f'{user_id}/media', data={'image_url':image_url, 'caption':caption(post)})
    creation_id = container['id']
    for _ in range(12):
        state = call('GET', creation_id, params={'fields':'status_code,status'})
        if state.get('status_code') == 'FINISHED': break
        if state.get('status_code') in ('ERROR','EXPIRED'): raise RuntimeError('Meta media container status: '+str(state))
        time.sleep(10)
    else: raise RuntimeError('Meta media container did not finish processing in 2 minutes.')
    result = call('POST', f'{user_id}/media_publish', data={'creation_id':creation_id})
    return result.get('id')

def git_publish_image(image_path):
    owner, repo, branch = (os.getenv('GITHUB_OWNER',''), os.getenv('GITHUB_REPO',''), os.getenv('GITHUB_BRANCH','main'))
    base = os.getenv('IMAGE_BASE_URL','').rstrip('/')
    if not all([owner,repo,base]) or 'YOUR_GITHUB' in base:
        raise RuntimeError('Configure GITHUB_OWNER, GITHUB_REPO and IMAGE_BASE_URL in .env.')
    # The working directory must be a clone of the public image-hosting repository.
    subprocess.run(['git','add',str(image_path.relative_to(ROOT))], cwd=ROOT, check=True)
    diff = subprocess.run(['git','diff','--cached','--quiet'], cwd=ROOT)
    if diff.returncode == 0: raise RuntimeError('No new image was staged for public hosting.')
    subprocess.run(['git','-c','user.name=CMR CLASSES Bot','-c','user.email=cmr-bot@users.noreply.github.com','commit','-m',f'Add daily post {TODAY}'], cwd=ROOT, check=True)
    subprocess.run(['git','push','origin',branch], cwd=ROOT, check=True)
    return f'{base}/{image_path.relative_to(ROOT).as_posix()}'

def run_daily(force_preview=False, publish_now=False):
    existing = read_json(LOG_PATH, [])
    if any(x.get('date') == TODAY and x.get('status') == 'published' for x in existing):
        print('Already published today; refusing to duplicate.'); return
    if any(x.get('date') == TODAY and x.get('status') == 'publishing_started' for x in existing):
        raise RuntimeError('A publish attempt may have reached Instagram. Check the account manually before retrying; duplicate protection has paused today.')
    post = generate_post()
    image = ROOT / 'posts' / f'{TODAY}.jpg'
    render(post, image)
    (ROOT / 'posts' / f'{TODAY}.json').write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding='utf-8')
    write_json(STATE_PATH, {'date':TODAY,'post':post,'image':str(image),'status':'preview_ready'})
    print('Preview generated:', image)
    print('Local review:', post.get('local_review'))
    if force_preview: return
    enabled = os.getenv('PUBLISH_ENABLED','false').lower() == 'true'
    if not (publish_now or enabled):
        log_event('preview_ready', topic_key=post['topic_key'], image=str(image))
        print('Publishing disabled. Set PUBLISH_ENABLED=true only after reviewing preview and testing credentials.')
        return
    # Commit the image to the public repo before Meta fetches the URL.
    image_url = git_publish_image(image)
    # Record intent before publish. If response is lost, stop and require manual verification to avoid duplicates.
    log_event('publishing_started', topic_key=post['topic_key'], image_url=image_url)
    media_id = publish(image_url, post)
    log_event('published', topic_key=post['topic_key'], media_id=media_id, image_url=image_url)
    write_json(STATE_PATH, {'date':TODAY,'post':post,'image':str(image),'image_url':image_url,'media_id':media_id,'status':'published'})
    print('Published successfully. Media ID:', media_id)

def weekly_report():
    since = (dt.date.fromisoformat(TODAY)-dt.timedelta(days=7)).isoformat()
    rows = [x for x in read_json(LOG_PATH,[]) if x.get('date','') >= since]
    lines = [f'# CMR CLASSES weekly report through {TODAY}', '', '| Date | Status | Topic | Media ID |', '|---|---|---|---|']
    for row in rows:
        lines.append('| ' + ' | '.join(str(row.get(k,'')) for k in ('date','status','topic_key','media_id')) + ' |')
    lines += ['', 'Note: this is a local publishing log. Reach, likes, saves, shares and enquiries are not fetched in this build.']
    out = ROOT / 'logs' / f'weekly-report-{TODAY}.md'
    out.write_text('\n'.join(lines), encoding='utf-8')
    print('Saved weekly report:', out)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['preview','run','report','test-ollama'])
    args = parser.parse_args()
    try:
        if args.command == 'preview': run_daily(force_preview=True)
        elif args.command == 'run': run_daily()
        elif args.command == 'report': weekly_report()
        elif args.command == 'test-ollama':
            print(ollama_chat('Return JSON only: {"ok":true,"message":"Ollama is working"}'))
    except Exception as e:
        log_event('failed', error=str(e))
        print('ERROR:', e, file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__': main()
