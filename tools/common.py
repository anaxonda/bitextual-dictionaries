#!/usr/bin/env python3
"""Adds the list of common words, for suggestions, to dictionaries made by build.py.

    uv run --no-project --with wordfreq python tools/common.py IN OUT fr es ...

It comes after the parts, deflated: lines "folded TAB word TAB rank", sorted by the
folded word (lowercase, without accents); the word is left out where it is the same.
"common" in the index is its [start, length], counted like a part's.

How common a word is comes from wordfreq (its data: CC BY-SA 4.0). Languages it
doesn't have, and lists that are too short, are filled up with the words that have
most meanings in the dictionary.
"""


import json,struct,sys,zlib,unicodedata,os,collections
MAGIC=b"BTDICT1\n"; MOST=30000
LETTERS={"ı":"i","ł":"l","ø":"o","đ":"d","œ":"oe","æ":"ae","ß":"ss"}
def fold(w,code):
    # as the readers do
    if code in ("hi","ja","zh"): return w.lower()
    if w.isascii(): return w.lower()
    w="".join(c for c in unicodedata.normalize("NFD",w.lower()) if unicodedata.category(c)[0]!="M")
    return "".join(LETTERS.get(c,c) for c in w)
def read(path):
    d=open(path,"rb").read(); n=struct.unpack("<I",d[8:12])[0]
    return json.loads(zlib.decompress(d[12:12+n],-15)),d[12+n:]
def words(info,body):
    """Every word: how many meanings, or 0 for a form."""
    out={}
    for _f,at,size in info["parts"]:
        for line in zlib.decompress(body[at:at+size],-15).decode().split("\n"):
            c=line.split("\t")
            if len(c)<2 or c[1][:1] in "#!": continue
            own=not (len(c)>2 and c[2]) or c[2].endswith("+")
            out[c[0]]=max(out.get(c[0],0),len(c[3].split("\x1f")) if own and len(c)>3 and c[3] else 0)
    return out
def ranked(code,have):
    try:
        import wordfreq
        top=wordfreq.top_n_list(code,200000) if code not in("grc","la") else []
    except Exception as e: print(code,"no counts:",e); top=[]
    caps=collections.defaultdict(list)
    for w in have: caps[w.lower()].append(w)
    out,seen=[],set()
    for w in top:
        for x in ([w] if w in have else caps.get(w,[])[:1]):
            if x not in seen and len(x)>1 or code in("zh","ja") and x not in seen: seen.add(x); out.append(x)
        if len(out)>=MOST: break
    if len(out)<MOST: # then the words with most meanings
        rest=sorted((w for w in have if w not in seen and have[w]>0 and 1<len(w)<24 and w[0].isalpha()),key=lambda w:(-have[w],len(w),w))
        out+=rest[:MOST-len(out)]
    return out
def main():
    src,dst,*codes=sys.argv[1:]
    for code in codes:
        info,body=read(f"{src}/{code}.dict"); info.pop("common",None)
        if info.get("body"): body=body[:info["body"]]
        have=words(info,body); top=ranked(code,have)
        # lines "folded TAB word TAB rank", without the word where it is the same, by the folded word
        rows=sorted((fold(w,code).encode(),i,w) for i,w in enumerate(top))
        text="\n".join(f"{f.decode()}\t{'' if f.decode()==w else w}\t{i}" for f,i,w in rows).encode()
        z=zlib.compressobj(9,zlib.DEFLATED,-15); data=z.compress(text)+z.flush()
        info["common"]=[len(body),len(data)]; info["body"]=len(body)
        z=zlib.compressobj(9,zlib.DEFLATED,-15); idx=z.compress(json.dumps(info,ensure_ascii=False,separators=(",",":")).encode())+z.flush()
        tmp=f"{dst}/{code}.dict.new"
        with open(tmp,"wb") as f: f.write(MAGIC+struct.pack("<I",len(idx))+idx+body+data)
        os.replace(tmp,f"{dst}/{code}.dict")
        print(code,len(top),"words",len(text)//1024,"KB in memory",len(data)//1024,"KB in the file; first:",*top[:6],flush=True)
main()
