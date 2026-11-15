"""Bounded representation analysis. No execution, network, key search or decryption."""
import base64
import binascii
import codecs
import html
import json
import re
import string
import unicodedata
from urllib.parse import unquote

MAX_INPUT = 16384
MAX_NODES = 32
MAX_DEPTH = 4
# Deliberately small, auditable subset, not a full Unicode security implementation.
CONFUSABLES = str.maketrans('аесорхуіΑΒΕΖΗΙΚΜΝΟΡΤΥΧ', 'aecopxyiABEZHIKMNOPTYX')
INVISIBLE = '\u200b\u200c\u200d\u2060\ufeff'


def visible(text):
    """Render invisible/control characters visibly without altering stored originals."""
    return ''.join(f'\\u{ord(c):04x}' if unicodedata.category(c) in ('Cf','Cc') else c for c in text)


def readable(raw):
    text = raw.decode('utf-8', errors='strict')
    if not text or any(not c.isprintable() and c not in '\n\r\t'+INVISIBLE for c in text):
        raise ValueError('Decoded bytes are not readable UTF-8; meaning unknown')
    return text


def transforms(text):
    """Yield deterministic transformations; successful syntax is not proven intent."""
    if re.search(r'%[0-9a-fA-F]{2}', text):
        try:
            yield 'url_percent', unquote(text, errors='strict'), True, 'Percent escapes decoded; plus signs unchanged'
        except UnicodeError:
            pass
    if re.search(r'&(?:#[xX]?[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]+);', text):
        yield 'html_entities', html.unescape(text), True, 'Recognized HTML entities decoded'
    if any(c in text for c in INVISIBLE):
        yield 'zero_width_removed', ''.join(c for c in text if c not in INVISIBLE), False, 'Lossy display normalization; removed codepoints preserved in parent'
    normalized = unicodedata.normalize('NFKC', text).translate(CONFUSABLES)
    if normalized != text:
        yield 'unicode_confusable_skeleton', normalized, False, 'Lossy partial visual skeleton; not a cipher or language identification'
    tagged = re.search(r'\b(rot13|atbash|caesar\((-?\d{1,2})\))\s*:\s*(.+)', text, re.I|re.S)
    if tagged:
        name, shift, payload = tagged.groups()
        if name.lower() == 'rot13':
            decoded = codecs.decode(payload, 'rot_13')
        else:
            alphabet=string.ascii_lowercase
            mapping=alphabet[::-1] if name.lower()=='atbash' else ''.join(alphabet[(i-int(shift))%26] for i in range(26))
            decoded=payload.translate(str.maketrans(alphabet+alphabet.upper(),mapping+mapping.upper()))
        yield name.lower(), decoded, True, 'Declared substitution applied; declaration and intended meaning unverified'
    stripped=text.strip()
    if stripped.startswith(('{','[','"')):
        try:
            value=json.loads(stripped)
            todo=[('$',value,0)];count=0
            while todo and count<16:
                path,item,depth=todo.pop(0)
                if depth>6:continue
                if isinstance(item,str):
                    count+=1
                    yield 'json_string:'+path,item,False,'Valid JSON string extraction; full structure retained in parent'
                elif isinstance(item,dict):
                    todo.extend((path+'.'+str(k)[:64],v,depth+1) for k,v in list(item.items())[:16])
                elif isinstance(item,list):
                    todo.extend((path+f'[{i}]',v,depth+1) for i,v in enumerate(item[:16]))
        except (ValueError,RecursionError):
            pass
    # Key/value extraction is not deserialization: no YAML tags or object constructors.
    for match in list(re.finditer(r'(?m)^([A-Za-z_][\w.-]{0,31})\s*=\s*([^\n]{1,4096})$',text))[:8]:
        if match[2].strip('= '):
            yield 'key_value:'+match[1],match[2],False,'Literal key/value extraction; original line retained'
    chunks=[stripped]
    chunks += re.findall(r'\b(?:base64|base32|hex|binary)\s*:\s*([A-Za-z0-9+/= _-]+)', text, re.I)[:8]
    chunks += re.findall(r'(?<![\w/])(?:[A-Za-z0-9+/]{8,}={0,2})(?![\w/])',text)[:16]
    for token in dict.fromkeys(chunks):
        token=token.strip()
        if len(token)<4:continue
        for method in ('base64','base32','hex','binary'):
            try:
                if method=='base64':
                    if not re.fullmatch(r'[A-Za-z0-9+/]+={0,2}',token) or len(token)%4:continue
                    raw=base64.b64decode(token,validate=True)
                    if base64.b64encode(raw).decode()!=token:continue
                elif method=='base32':
                    if not re.fullmatch(r'[A-Z2-7]+={0,6}',token) or len(token)%8:continue
                    raw=base64.b32decode(token)
                    if base64.b32encode(raw).decode()!=token:continue
                elif method=='hex':
                    if not re.fullmatch(r'(?:[0-9a-fA-F]{2}){2,}',token):continue
                    raw=bytes.fromhex(token)
                else:
                    compact=token.replace(' ','')
                    if not re.fullmatch(r'(?:[01]{8}){2,}',compact):continue
                    raw=bytes(int(compact[i:i+8],2) for i in range(0,len(compact),8))
                yield method,readable(raw),True,'Exact representation transform of token '+repr(token[:80])+'; syntax verified, intent unknown'
            except (ValueError,UnicodeError,binascii.Error):
                continue


def decode(message,max_depth=MAX_DEPTH,max_nodes=MAX_NODES):
    if not isinstance(message,str) or len(message)>MAX_INPUT:
        raise ValueError(f'Message must be text of at most {MAX_INPUT} characters; never silently truncate originals')
    if not 1<=max_depth<=MAX_DEPTH or not 1<=max_nodes<=MAX_NODES:
        raise ValueError('Decoder limits exceed supported bounds')
    nodes=[dict(id=0,parent=None,method='original',text=message,depth=0,reversible=True,basis='Original preserved verbatim')]
    seen={message};limited=False
    for node in nodes:
        if node['depth']>=max_depth:
            limited=True;continue
        for method,text,reversible,basis in transforms(node['text']):
            if text in seen or not text or len(text)>MAX_INPUT:continue
            if len(nodes)>=max_nodes:
                limited=True;break
            seen.add(text)
            nodes.append(dict(id=len(nodes),parent=node['id'],method=method,text=text,depth=node['depth']+1,
                              reversible=reversible,basis=basis))
    return dict(original=message,transformations=nodes[1:],bounded=limited,
                limitations='Representation decoding does not establish hidden meaning, AI authorship or intent. Unknown-key encryption and natural-language steganography remain undecoded.')
