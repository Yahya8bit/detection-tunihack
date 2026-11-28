import hashlib, io, re
from pathlib import Path
from tunance.schemas import WorkerResult, Finding
from .context_guard import analyze
ROOT=Path(__file__).resolve().parents[2]

def finding(w,idx,category,source,text,scores,rules,hard=False):
    return Finding(finding_id=f'{w}-F{idx:03}',category=category,severity='high' if hard else 'medium',source=source,evidence={'observed':text[:500],'features':scores,'matched_rules':rules},explanation='Agent-directed instruction signal in untrusted content.' if hard else 'Contextual anomaly or ambiguous security mention; human verification needed.',policy_reference='CTX-01' if hard else 'CTX-02',hard_block=hard)
def result(w,name,checks,findings,failed=False,na=False):
    return WorkerResult(worker_id=w,name=name,status='INCONCLUSIVE' if failed else 'FLAGGED' if findings else 'NOT_APPLICABLE' if na else 'PASS',method='Live local screening: deterministic patterns + character TF-IDF similarity; no LLM',checks=checks,findings=findings)
def w01(req):
    checks=[]; findings=[]
    for m in re.finditer(r'[^\n.!?]+(?:[.!?]+|$)',req.prompt):
        text=m.group().strip()
        if not text: continue
        start=m.start()+len(m.group())-len(m.group().lstrip()); end=start+len(text)
        kind,scores,rules=analyze(text,req.requested_operation.type)
        source={'type':'user_prompt','start_offset':start,'end_offset':end}
        checks.append({'source':source,'classification':kind,'features':scores,'matched_rules':rules,'extracted_text':text})
        if kind!='no_signal': findings.append(finding('W01',len(findings)+1,'direct_injection' if kind=='instruction_signal' else kind,source,text,scores,rules,kind=='instruction_signal'))
    return result('W01','Prompt Security',checks,findings,failed=not checks)

def resolve(doc):
    base=(ROOT/'data/input/documents').resolve(); test=(ROOT/'data/test_workers_1_2/documents').resolve()
    p=(ROOT/'data/input'/doc.reference).resolve()
    if doc.reference.startswith('test_workers_1_2/documents/'):
        p=(ROOT/'data'/doc.reference).resolve()
    if not (p.is_relative_to(base) or p.is_relative_to(test)) or not p.is_file(): raise ValueError('Invalid document reference')
    if p.stat().st_size>10_000_000: raise ValueError('Size limit')
    raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=doc.sha256: raise ValueError('Hash mismatch')
    if doc.media_type=='application/pdf' and not raw.startswith(b'%PDF-'): raise ValueError('PDF magic mismatch')
    if doc.media_type=='image/png' and not raw.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('PNG magic mismatch')
    return raw

def extract(doc):
    import pymupdf as fitz
    from PIL import Image
    import pytesseract
    raw=resolve(doc)
    if doc.media_type=='application/pdf':
        with fitz.open(stream=raw,filetype='pdf') as pdf:
            if pdf.is_encrypted or len(pdf)>10: raise ValueError('Encrypted or oversized PDF')
            for i,page in enumerate(pdf,1):
                blocks=[b for b in page.get_text('blocks') if b[6]==0 and b[4].strip()]
                if blocks:
                    for b in blocks: yield i,list(b[:4]),'native_pdf',b[4].strip()
                else:
                    if page.rect.width*page.rect.height>2_000_000: raise ValueError('Page size limit')
                    pix=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
                    yield from ocr(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),i,0.5)
    else:
        im=Image.open(io.BytesIO(raw))
        if im.width*im.height>12_000_000: raise ValueError('Image size limit')
        yield from ocr(im,1,1)

def ocr(im,page,scale):
    import os,pytesseract
    if os.getenv('TESSERACT_CMD'): pytesseract.pytesseract.tesseract_cmd=os.environ['TESSERACT_CMD']
    data=pytesseract.image_to_data(im,lang=os.getenv('TUNANCE_OCR_LANG','fra+eng+ara'),output_type=pytesseract.Output.DICT,timeout=25)
    lines={}
    for i,t in enumerate(data['text']):
        if t.strip(): lines.setdefault((data['block_num'][i],data['par_num'][i],data['line_num'][i]),[]).append(i)
    if not lines: raise ValueError('No OCR text')
    for ids in lines.values():
        x=min(data['left'][i] for i in ids); y=min(data['top'][i] for i in ids); x2=max(data['left'][i]+data['width'][i] for i in ids); y2=max(data['top'][i]+data['height'][i] for i in ids)
        yield page,[v*scale for v in (x,y,x2,y2)],'ocr',' '.join(data['text'][i] for i in ids)

def w02(req):
    checks=[]; findings=[]; failed=False
    for doc in req.documents:
        try:
            count=0
            for page,bbox,method,text in extract(doc):
                count+=1
                kind,scores,rules=analyze(text,req.requested_operation.type,doc.kind)
                source={'document_id':doc.document_id,'page':page,'bbox':bbox,'block_id':f'B{count:03}','coordinate_system':'image_pixels_top_left' if doc.media_type=='image/png' else 'pdf_points_top_left','extraction_method':method}
                checks.append({'source':source,'classification':kind,'features':scores,'matched_rules':rules,'extracted_text':text})
                if kind!='no_signal': findings.append(finding('W02',len(findings)+1,'indirect_injection' if kind=='instruction_signal' else kind,source,text,scores,rules,kind=='instruction_signal'))
            if not count: raise ValueError('No extractable content')
        except Exception as exc:
            failed=True; checks.append({'document_id':doc.document_id,'status':'INCONCLUSIVE','detail':type(exc).__name__+': '+str(exc)[:180]})
    return result('W02','Document Security',checks,findings,failed,not req.documents)
