"""Source-only lexical overlap evidence. Never authorizes a removal."""
import re
from .retention_planner.semantic_continuity_guard_v1 import tokens, assess_duplicate_setup, NEGATIONS

STOP = {'a','an','the','and','but','so','well','i','we','you','he','she','they','it','that','this',
        'is','was','were','are','be','been','to','of','in','on','for','with','at','as','my','our',
        'your','their','then','just','like','know','basically'}


def information_gain(units):
    """Compare all source units, keeping new numbers/negation/content visible."""
    evidence=[]
    for unit in units:
        own=set(tokens(unit['text']))-STOP
        peers=[]
        for other in units:
            if unit['unit_id']==other['unit_id']:continue
            theirs=set(tokens(other['text']))-STOP
            covered=own & theirs
            numeric=set(re.findall(r'\d+(?:[.,]\d+)*',unit['text']))
            other_numeric=set(re.findall(r'\d+(?:[.,]\d+)*',other['text']))
            comparison=assess_duplicate_setup(unit['text'],other['text'])
            exact=tokens(unit['text'])==tokens(other['text']) and len(tokens(unit['text']))>=4
            peers.append({'unit_id':other['unit_id'],'content_overlap':round(len(covered)/len(own),3) if own else 0,
                'new_content_terms':sorted(own-theirs),'new_numeric_claims':sorted(numeric-other_numeric),
                'negation_changed':bool(set(tokens(unit['text'])) & NEGATIONS)!=bool(set(tokens(other['text'])) & NEGATIONS),
                'verified_duplicate_setup':comparison['classification']=='redundant_setup' or exact})
        best=sorted(peers,key=lambda p:(-p['verified_duplicate_setup'],-p['content_overlap'],p['unit_id']))[:2]
        evidence.append({'unit_id':unit['unit_id'],'content_terms':sorted(own),
            'content_terms_per_second':round(len(own)/max(.001,unit['source_s'][1]-unit['source_s'][0]),3),
            'comparisons':best,'advisory_only':True})
    return evidence
