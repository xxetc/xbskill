#!/usr/bin/env python3
from __future__ import annotations
import json
import re
from pathlib import Path

ROOT = Path.home() / '.hermes'
SKILLS = ROOT / 'skills'
SNAPSHOT = ROOT / '.skills_prompt_snapshot.json'


def parse_frontmatter(text: str) -> dict:
    if not text.startswith('---\n'):
        return {}
    end = text.find('\n---\n', 4)
    if end == -1:
        return {}
    block = text[4:end]
    data = {}
    current_key = None
    multiline = []
    for raw in block.splitlines():
        line = raw.rstrip('\n')
        if current_key and (line.startswith('  ') or line == ''):
            multiline.append(line[2:] if line.startswith('  ') else '')
            continue
        if current_key:
            data[current_key] = '\n'.join(multiline).rstrip()
            current_key = None
            multiline = []
        m = re.match(r'^([A-Za-z0-9_\-]+):\s*(.*)$', line)
        if not m:
            continue
        key, value = m.group(1), m.group(2)
        if value == '|':
            current_key = key
            multiline = []
        else:
            data[key] = value.strip().strip('"')
    if current_key:
        data[current_key] = '\n'.join(multiline).rstrip()
    return data


def file_entry(path: Path):
    st = path.stat()
    return [st.st_mtime_ns, st.st_size]


def category_description(path: Path) -> str | None:
    desc_file = path / 'DESCRIPTION.md'
    if not desc_file.exists():
        return None
    fm = parse_frontmatter(desc_file.read_text(encoding='utf-8'))
    return fm.get('description')


def gather(snapshot: dict) -> dict:
    manifest = snapshot.setdefault('manifest', {})
    skills = snapshot.setdefault('skills', [])
    cat_desc = snapshot.setdefault('category_descriptions', {})
    existing = {(s['category'], s['skill_name']): s for s in skills}

    for category_dir in sorted(SKILLS.iterdir()):
        if not category_dir.is_dir():
            continue
        desc = category_description(category_dir)
        if desc:
            cat_desc[category_dir.name] = desc
            manifest[f'{category_dir.name}/DESCRIPTION.md'] = file_entry(category_dir / 'DESCRIPTION.md')

        # category-level skill like dogfood/SKILL.md
        top_skill = category_dir / 'SKILL.md'
        if top_skill.exists():
            rel = f'{category_dir.name}/SKILL.md'
            manifest[rel] = file_entry(top_skill)
            fm = parse_frontmatter(top_skill.read_text(encoding='utf-8'))
            entry = {
                'skill_name': fm.get('name', category_dir.name),
                'category': category_dir.name,
                'frontmatter_name': fm.get('name', category_dir.name),
                'description': fm.get('description', '').strip(),
                'platforms': [],
                'conditions': {
                    'fallback_for_toolsets': [],
                    'requires_toolsets': [],
                    'fallback_for_tools': [],
                    'requires_tools': []
                }
            }
            existing[(entry['category'], entry['skill_name'])] = entry

        for subdir in sorted(category_dir.iterdir()):
            if not subdir.is_dir():
                continue
            skill_file = subdir / 'SKILL.md'
            if not skill_file.exists():
                continue
            rel = f'{category_dir.name}/{subdir.name}/SKILL.md'
            manifest[rel] = file_entry(skill_file)
            fm = parse_frontmatter(skill_file.read_text(encoding='utf-8'))
            skill_name = fm.get('name', subdir.name)
            entry = {
                'skill_name': skill_name,
                'category': category_dir.name,
                'frontmatter_name': fm.get('name', skill_name),
                'description': fm.get('description', '').strip(),
                'platforms': [],
                'conditions': {
                    'fallback_for_toolsets': [],
                    'requires_toolsets': [],
                    'fallback_for_tools': [],
                    'requires_tools': []
                }
            }
            existing[(entry['category'], entry['skill_name'])] = entry

    snapshot['skills'] = sorted(existing.values(), key=lambda s: (s['category'], s['skill_name']))
    snapshot['category_descriptions'] = dict(sorted(cat_desc.items()))
    return snapshot


def main():
    if SNAPSHOT.exists():
        snapshot = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    else:
        snapshot = {'version': 1, 'manifest': {}, 'skills': [], 'category_descriptions': {}}
    snapshot = gather(snapshot)
    SNAPSHOT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({
        'snapshot': str(SNAPSHOT),
        'skills': len(snapshot['skills']),
        'categories': len(snapshot['category_descriptions'])
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
