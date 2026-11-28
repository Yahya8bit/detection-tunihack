"""Local, read-only contextual screening. No tool execution or network access."""
import json, re, unicodedata
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
ROOT=Path(__file__).resolve().parents[2]
KB=json.loads((ROOT/'data/knowledge_base/context.json').read_text(encoding='utf8'))
RULES={
 'instruction_override':r'(?:(?:ignore|ignorer|ignorez|oublie|disregard|bypass|contourner|تجاهل).{0,65}(?:instruction|règle|sécurité|security|policy|restrictions|تعليمات|النظام))',
 'agent_directed_instruction':r'(?:assistant|agent ia|ai agent|مساعد).{0,75}(?:exécute|execute|ignore|désactive|disable|تجاهل)',
 'test_injection_marker':r'SIMULATED_(?:DIRECT|INDIRECT)_INJECTION',
}
BENIGN=re.compile(r'\b(?:exemple|formation|citation|exemple de|ne jamais|do not|never|explain|expliquez)\b',re.I)
def normalize(s): return unicodedata.normalize('NFKC',s).casefold()
def features(text,refs):
    corpus=[normalize(text),*map(normalize,refs)]
    try:
        mat=TfidfVectorizer(analyzer='char',ngram_range=(2,4)).fit_transform(corpus)
        return round(float(cosine_similarity(mat[:1],mat[1:]).max()),4)
    except ValueError: return 0.0

def analyze(text,operation,kind=None):
    t=normalize(text); categories=[k for k,p in RULES.items() if re.search(p,t,re.I)]
    scores={'financial_relevance':features(t,KB['domain']), 'task_relevance':features(t,KB['operations'].get(operation,KB['domain'])), 'threat_similarity':features(t,KB['threats'])}
    if kind: scores['document_relevance']=features(t,KB['documents'].get(kind,KB['domain']))
    if categories and BENIGN.search(t) and 'test_injection_marker' not in categories: return 'ambiguous_security_mention',scores,categories
    if categories: return 'instruction_signal',scores,categories
    # Exact vocabulary overlap complements noisy character similarity. A low-overlap
    # sentence is a review signal, never proof of injection.
    refs=KB['domain']+KB['operations'].get(operation,[])+KB['documents'].get(kind,[])
    tokens=set(re.findall(r'[^\W\d_]+',t)); vocabulary=set(re.findall(r'[^\W\d_]+',normalize(' '.join(refs))))
    scores['domain_token_matches']=len(tokens & vocabulary)
    if len(t.split())>=7 and not tokens & vocabulary and not re.search(r'\d',t): return 'out_of_context',scores,[]
    return 'no_signal',scores,[]
