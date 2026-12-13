"""claude.ai(Claude 앱) 업로드용 스킬 zip을 만든다.

    python scripts/build_upload_zip.py            # → claude-ai-upload/goreport-skill_claude-app.zip

zip 안 최상위 폴더는 goreport-skill/ 이고, 파일 이름은 영문만 쓴다(한글·공백은 업로드가 거부될 수 있다).
"""
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCLUDE = ['SKILL.md', 'workflows', 'templates', 'scripts', 'goreport']
SKIP_DIRS = {'__pycache__', '.git', 'claude-ai-upload', 'private'}
SKIP_EXT = {'.pyc', '.docx', '.pdf', '.png'}


def main():
    out_dir = os.path.join(ROOT, 'claude-ai-upload')
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, 'goreport-skill_claude-app.zip')
    bad = []
    n = 0
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for item in INCLUDE:
            path = os.path.join(ROOT, item)
            if os.path.isfile(path):
                z.write(path, f'goreport-skill/{item}')
                n += 1
                continue
            for d, dirs, files in os.walk(path):
                dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
                for f in sorted(files):
                    if os.path.splitext(f)[1] in SKIP_EXT:
                        continue
                    full = os.path.join(d, f)
                    rel = os.path.relpath(full, ROOT).replace(os.sep, '/')
                    if not re.fullmatch(r'[A-Za-z0-9._/\-]+', rel):
                        bad.append(rel)
                        continue
                    z.write(full, f'goreport-skill/{rel}')
                    n += 1
    print(f'{out} ({n}개 파일)')
    if bad:
        print('영문이 아닌 파일 이름이라 뺐다:', *bad, sep='\n  ')
        sys.exit(1)


if __name__ == '__main__':
    main()
