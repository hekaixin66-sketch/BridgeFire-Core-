#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path


def _safe_json(v):
    if isinstance(v, str):
        v = v.strip()
        if v in ('null', 'None'):
            return None
        if v in ('true', 'True'):
            return True
        if v in ('false', 'False'):
            return False
    try:
        return json.loads(v)
    except Exception:
        return v


def parse_yaml_like_block(lines, start_index, parent_indent):
    data = {}
    i = start_index
    while i < len(lines):
        raw = lines[i].rstrip('\n')
        if not raw.strip():
            i += 1
            continue
        indent = len(raw) - len(raw.lstrip(' '))
        if indent <= parent_indent:
            break
        stripped = raw.strip()

        if ': |' in stripped:
            key = stripped.split(':', 1)[0].strip()
            i += 1
            block_lines = []
            while i < len(lines):
                nxt = lines[i].rstrip('\n')
                if not nxt.strip():
                    block_lines.append('')
                    i += 1
                    continue
                nxt_indent = len(nxt) - len(nxt.lstrip(' '))
                if nxt_indent <= indent:
                    break
                block_lines.append(nxt[indent + 2:] if len(nxt) >= indent + 2 else nxt.strip())
                i += 1
            data[key] = '\n'.join(block_lines).strip('\n')
            continue

        if stripped.endswith(':') and not stripped.startswith('- '):
            key = stripped[:-1].strip()
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                next_raw = lines[j].rstrip('\n')
                next_indent = len(next_raw) - len(next_raw.lstrip(' '))
                next_stripped = next_raw.strip()
                if next_indent > indent and next_stripped.startswith('- '):
                    arr = []
                    i = j
                    while i < len(lines):
                        item_raw = lines[i].rstrip('\n')
                        if not item_raw.strip():
                            i += 1
                            continue
                        item_indent = len(item_raw) - len(item_raw.lstrip(' '))
                        item_stripped = item_raw.strip()
                        if item_indent <= indent:
                            break
                        if item_indent == indent + 2 and item_stripped.startswith('- '):
                            arr.append(_safe_json(item_stripped[2:].strip()))
                            i += 1
                            continue
                        break
                    data[key] = arr
                    continue
                elif next_indent > indent:
                    nested, new_i = parse_yaml_like_block(lines, j, indent)
                    data[key] = nested
                    i = new_i
                    continue
            data[key] = {}
            i += 1
            continue

        if ': ' in stripped and not stripped.startswith('- '):
            key, value = stripped.split(':', 1)
            data[key.strip()] = _safe_json(value.strip())
            i += 1
            continue

        i += 1

    return data, i


def flatten_nested(nested):
    fields = {}
    copy = nested.get('copy', {}) if isinstance(nested.get('copy'), dict) else {}
    cover = nested.get('cover', {}) if isinstance(nested.get('cover'), dict) else {}
    publish = nested.get('publish', {}) if isinstance(nested.get('publish'), dict) else {}
    metrics = nested.get('metrics', {}) if isinstance(nested.get('metrics'), dict) else {}

    for k in ('title', 'content', 'body', 'tags', 'products', 'keywords', 'cover_hook'):
        if k in copy:
            fields['content' if k == 'body' else k] = copy[k]
    for k in ('cover_path', 'style_tags', 'prompt', 'variant_summary'):
        if k in cover:
            fields[k] = cover[k]
    for k in ('note_id', 'note_url', 'publish_status', 'publish_error', 'cleanup_status', 'cleanup_paths'):
        if k in publish:
            fields[k] = publish[k]
    for k in ('views', 'likes', 'comments', 'ctr', 'diagnosis', 'recommendations', 'feed_id', 'xsec_token'):
        if k in metrics:
            fields[k] = metrics[k]
    return fields


def _looks_like_top_level_field_start(stripped: str):
    return bool(re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*=', stripped)) or bool(re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*:\s*$', stripped)) or bool(re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*:\s+.+$', stripped))


def parse_state_block(text: str):
    m = re.search(r'\[STATE\](.*?)\[/STATE\]', text, re.S)
    if not m:
        return None
    body = m.group(1)
    lines = body.splitlines()
    raw = {}
    nested = {}
    i = 0
    while i < len(lines):
        line = lines[i].rstrip('\n')
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        if '=' in stripped and re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*=', stripped):
            k, v = stripped.split('=', 1)
            key = k.strip()
            value_lines = [v]
            i += 1
            while i < len(lines):
                nxt = lines[i].rstrip('\n')
                nxt_stripped = nxt.strip()
                if _looks_like_top_level_field_start(nxt_stripped):
                    break
                value_lines.append(nxt)
                i += 1
            raw[key] = _safe_json('\n'.join(value_lines).strip())
            continue

        if stripped.endswith(':') and not stripped.startswith('- '):
            key = stripped[:-1].strip()
            block, new_i = parse_yaml_like_block(lines, i + 1, len(line) - len(line.lstrip(' ')))
            nested[key] = block
            i = new_i
            continue

        if ': ' in stripped and not stripped.startswith('- ') and re.match(r'^[A-Za-z_][A-Za-z0-9_]*\s*:\s+.+$', stripped):
            k, v = stripped.split(':', 1)
            raw[k.strip()] = _safe_json(v.strip())
            i += 1
            continue

        i += 1

    normalized = {'raw': raw.copy(), 'nested': nested}

    task_id = raw.get('task_id')
    task_stage = raw.get('task_stage')
    phase = raw.get('phase')
    status = raw.get('status')

    if not task_stage and phase:
        phase_to_stage = {
            'copywriting': 'copy_generated' if status == 'success' else 'copy_failed',
            'copy_polish': 'copy_polished' if status == 'success' else 'copy_polish_failed',
            'cover_design': 'cover_generated' if status == 'success' else 'cover_failed',
            'publish_precheck': 'publish_precheck_passed' if status == 'success' else 'publish_precheck_failed',
            'publish_submit': 'publish_submit_succeeded' if status == 'success' else 'publish_submit_failed',
            'publish_verify': 'publish_verify_passed' if status == 'success' else 'publish_verify_failed',
            'publish': 'publish_succeeded' if status == 'success' else 'publish_blocked',
            'manual_metrics_feedback': 'manual_metrics_feedback_received',
            'retrospective': 'retrospective_written'
        }
        task_stage = phase_to_stage.get(phase)

    normalized['task_id'] = task_id
    normalized['task_stage'] = task_stage

    field_aliases = {
        'title': 'title', 'content': 'content', 'body': 'content', 'tags': 'tags', 'products': 'products', 'keywords': 'keywords',
        'cover_hook': 'cover_hook', 'cover_path': 'cover_path', 'style_tags': 'style_tags', 'prompt': 'prompt', 'variant_summary': 'variant_summary',
        'note_id': 'note_id', 'note_url': 'note_url', 'publish_status': 'publish_status', 'publish_error': 'publish_error',
        'cleanup_status': 'cleanup_status', 'cleanup_paths': 'cleanup_paths', 'duplicate_check': 'duplicate_check',
        'duplicate_content': 'duplicate_content', 'duplicate_image': 'duplicate_image', 'reason': 'reason',
        'account_id': 'account_id', 'resolved_account_id': 'resolved_account_id', 'job_id': 'job_id', 'feed_id': 'feed_id', 'xsec_token': 'xsec_token',
        'verify_status': 'verify_status', 'verify_reason': 'verify_reason', 'publish_visible': 'publish_visible', 'product_visible': 'product_visible',
        'cover_visible': 'cover_visible', 'views': 'views', 'likes': 'likes', 'comments': 'comments', 'ctr': 'ctr', 'diagnosis': 'diagnosis',
        'recommendations': 'recommendations', 'confidence': 'confidence', 'notes': 'notes', 'memory_candidate': 'memory_candidate'
    }

    fields = {}
    for k, target in field_aliases.items():
        if k in raw:
            fields[target] = raw[k]

    nested_fields = flatten_nested(nested)
    fields.update(nested_fields)

    normalized['fields'] = fields
    return normalized


def main():
    if len(sys.argv) < 2:
        print('Usage: state_block_normalizer.py <text_or_@file>', file=sys.stderr)
        sys.exit(1)

    arg = sys.argv[1]
    text = Path(arg[1:]).read_text(encoding='utf-8') if arg.startswith('@') else arg
    parsed = parse_state_block(text)
    if not parsed:
        print('No [STATE] block found', file=sys.stderr)
        sys.exit(2)
    print(json.dumps(parsed, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
