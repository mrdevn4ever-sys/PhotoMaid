"""Fail-closed resource decoding/traversal for the read-only diagnostic.

Synthetic controls are not evidence of native plutil or installed resources.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import re
import stat
import subprocess
import time
import xml.etree.ElementTree as ET
from xml.parsers.expat import ExpatError

MAX_BYTES = 32 * 1024 * 1024
MAX_DEPTH = 64
LOCALE = re.compile(r'[a-z]{2,3}(?:[-_](?:[A-Z][a-z]{3}|[A-Z]{2}|[0-9]{3}))*')


class DuplicateKeyError(ValueError):
    pass


class UniqueDict(dict):
    def __setitem__(self, key, value):
        if type(key) is not str:
            raise ValueError('Resource dictionary keys must be strings')
        if key in self:
            raise DuplicateKeyError('Duplicate source dictionary key')
        super().__setitem__(key, value)


def unique_pairs(pairs):
    value = UniqueDict()
    for key, child in pairs:
        value[key] = child
    return value


def decoded_text(raw):
    if raw.startswith((b'\xff\xfe\x00\x00', b'\x00\x00\xfe\xff')):
        return raw.decode('utf-32')
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16')
    return raw.decode('utf-8-sig')


def openstep_string(token):
    if not token.startswith('"'):
        return token
    raw, out, index = token[1:-1], [], 0
    escapes = {'n': '\n', 'r': '\r', 't': '\t', 'b': '\b', 'f': '\f',
               '"': '"', "'": "'", '\\': '\\'}
    while index < len(raw):
        if raw[index] != '\\':
            out.append(raw[index]); index += 1; continue
        index += 1
        if index >= len(raw):
            raise ValueError('Truncated OpenStep escape')
        char = raw[index]
        if char in escapes:
            out.append(escapes[char]); index += 1
        elif char in ('u', 'U'):
            value = raw[index + 1:index + 5]
            if not re.fullmatch(r'[0-9a-fA-F]{4}', value):
                raise ValueError('Unsupported OpenStep Unicode escape')
            out.append(chr(int(value, 16))); index += 5
        elif char in '01234567':
            value = re.match(r'[0-7]{1,3}', raw[index:])[0]
            out.append(chr(int(value, 8))); index += len(value)
        elif char in '\r\n':
            index += 2 if raw[index:index + 2] == '\r\n' else 1
        else:
            raise ValueError('Unproved OpenStep escape')
    return ''.join(out).encode('utf-16-le', errors='surrogatepass').decode('utf-16-le')


def openstep_dictionary(raw):
    text = decoded_text(raw)
    lexer = re.compile(r'\s+|/\*.*?\*/|//[^\r\n]*|"(?:\\.|[^"\\])*"|[=;{}]|[A-Za-z0-9_./:$-]+', re.S)
    tokens, index = [], 0
    while index < len(text):
        match = lexer.match(text, index)
        if match is None:
            raise ValueError('Unproved OpenStep strings grammar')
        token = match[0]; index = match.end()
        if token.isspace() or token.startswith(('/*', '//')):
            continue
        tokens.append(token)
    if tokens and tokens[0] == '{':
        if tokens[-1] != '}':
            raise ValueError('Unclosed OpenStep dictionary')
        tokens = tokens[1:-1]
    if len(tokens) % 4:
        raise ValueError('Incomplete OpenStep key/value pair')
    result = UniqueDict()
    for index in range(0, len(tokens), 4):
        key, equals, value, semicolon = tokens[index:index + 4]
        if equals != '=' or semicolon != ';' or key in ('=', ';', '{', '}') or value in ('=', ';', '{', '}'):
            raise ValueError('Unsupported OpenStep dictionary grammar')
        result[openstep_string(key)] = openstep_string(value)
    return result


def reject_constant(value):
    raise ValueError('Nonfinite JSON constant is not a resource value: ' + value)


def validate_value(value):
    pending = [(value, 0)]
    while pending:
        node, depth = pending.pop()
        if depth > MAX_DEPTH:
            raise ValueError('Resource nesting exceeds bounded parser depth')
        if isinstance(node, dict):
            pending.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            pending.extend((child, depth + 1) for child in node)
        elif isinstance(node, float) and not math.isfinite(node):
            raise ValueError('Nonfinite resource numeric value')
    return value


def validate_xml_plist(raw):
    # plistlib can silently keep only the last of two root values.
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ValueError('Malformed XML resource') from error
    if root.tag != 'plist' or len(root) != 1 or (root.text or '').strip() or set(root.attrib) - {'version'}:
        raise ValueError('Exactly one XML plist root value required')
    pending = [(root[0], 0)]
    scalar = {'string', 'data', 'integer', 'real', 'date', 'true', 'false'}
    while pending:
        node, depth = pending.pop()
        if depth > MAX_DEPTH or node.attrib or (node.tail or '').strip():
            raise ValueError('Unsupported XML plist structure or depth')
        children = list(node)
        if node.tag == 'dict':
            if len(children) % 2 or (node.text or '').strip():
                raise ValueError('XML dictionary needs complete key/value pairs')
            for key, value in zip(children[::2], children[1::2]):
                if key.tag != 'key' or len(key) or key.attrib or (key.tail or '').strip():
                    raise ValueError('XML dictionary requires a scalar key')
                pending.append((value, depth + 1))
        elif node.tag == 'array':
            if (node.text or '').strip():
                raise ValueError('XML array has stray text')
            pending.extend((child, depth + 1) for child in children)
        elif node.tag not in scalar or children or (node.tag in ('true', 'false') and (node.text or '').strip()):
            raise ValueError('Unsupported XML plist scalar or ignored child')


def load_plist(raw):
    try:
        return validate_value(plistlib.loads(raw, dict_type=UniqueDict))
    except AttributeError as error:
        # Python plistlib's malformed-date parser can dereference a missing
        # regex match. Keep this a per-resource parse error, not a lost scan.
        raise ValueError('Malformed plist scalar') from error


def decode(raw):
    if raw.startswith(b'bplist'):
        return load_plist(raw)
    text = decoded_text(raw)
    if text.lstrip().startswith('<'):
        validate_xml_plist(raw)
        return load_plist(raw)
    try:
        return validate_value(json.loads(text, object_pairs_hook=unique_pairs, parse_constant=reject_constant))
    except json.JSONDecodeError:
        pass
    checked = openstep_dictionary(raw)
    # Native conversion receives exactly the same immutable bytes, not a
    # pathname whose contents may change between parsing and hashing.
    result = subprocess.run(['/usr/bin/plutil', '-convert', 'json', '-o', '-', '--', '-'],
                            input=raw, capture_output=True, check=False, timeout=20)
    if result.returncode:
        raise ValueError('Resource could not be parsed by native plutil')
    converted = validate_value(json.loads(result.stdout, object_pairs_hook=unique_pairs,
                                         parse_constant=reject_constant))
    if not isinstance(converted, dict) or converted != checked:
        raise ValueError('Native plutil differs from duplicate-aware source parsing')
    return converted


def snapshot(path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('Resource exceeds bounded parser size')
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError('Resource grew beyond bounded parser size')
    return decode(raw), hashlib.sha256(raw).hexdigest()


def table(path):
    return snapshot(path)[0]


def resource_files(runtime_root, suffixes, deadline):
    library = runtime_root / 'System/Library'
    if not library.is_dir():
        raise ValueError('Actual runtime System/Library is missing')
    files, errors, pending = [], [], [library]
    def record(path, kind):
        errors.append({'resource': path.relative_to(runtime_root).as_posix(),
                       'error_type': kind, 'phase': 'traversal'})
    while pending:
        directory = pending.pop()
        if time.monotonic() >= deadline:
            record(directory, 'ScanBudgetExceeded'); break
        try:
            with os.scandir(directory) as entries:
                names = sorted(entry.name for entry in entries)
        except OSError as error:
            record(directory, type(error).__name__); continue
        for name in names:
            path = directory / name
            if time.monotonic() >= deadline:
                record(path, 'ScanBudgetExceeded'); pending.clear(); break
            try:
                # Classify ALL entries before suffix filtering; os.walk hides
                # DirEntry.is_dir errors by treating directories as files.
                info = path.lstat()
            except OSError as error:
                record(path, type(error).__name__); continue
            if stat.S_ISLNK(info.st_mode):
                record(path, 'UnvisitedSymlink'); continue
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif path.suffix in suffixes:
                if stat.S_ISREG(info.st_mode):
                    files.append(path)
                else:
                    record(path, 'UnvisitedNonregularResource')
        if time.monotonic() >= deadline:
            if not any(row['error_type'] == 'ScanBudgetExceeded' for row in errors):
                record(directory, 'ScanBudgetExceeded')
            break
    return sorted(files), errors
