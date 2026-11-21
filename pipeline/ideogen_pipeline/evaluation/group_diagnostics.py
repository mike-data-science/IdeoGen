"""Descriptive coverage ceilings and review eligibility, never inferred gold labels."""
from .pruner_replay import inter, minus, length, boundary_bands


def symmetric_difference(a,b):
    return length(minus(a,b))+length(minus(b,a))


def ceilings(candidate, discovery, fixture=None, tolerance=.3):
    if not fixture or not fixture.get('verified_remove_s'):
        return {'status':'removal_location_unknown','candidate':None,'whole_unit':None,
                'brute_force_bounded':None,'structured':None,'guard_eligible':None,'after_cap':None,
                'cap_exclusion_rate':len(discovery['cap_excluded_ids'])/discovery['prefilter_eligible_count'] if discovery['prefilter_eligible_count'] else 0.}
    keep=fixture.get('verified_keep_s',[]);remove=fixture['verified_remove_s']
    band=boundary_bands(keep,remove,tolerance);truth=minus(remove,band);protected=minus(keep,band)
    candidate_window=[[candidate['start'],candidate['end']]]
    def cover(spans):
        eligible=[s for s in spans if not length(inter([s],protected))]
        return length(inter(eligible,truth))
    groups=discovery['groups'];denominator=length(truth)
    whole=[];bounded=[];units=discovery['units']
    for i in range(len(units)):
        for j in range(i,len(units)):
            members=units[i:j+1]
            if not all(u['sentence_closed'] for u in members):continue
            span=[members[0]['source_s'][0],members[-1]['source_s'][1]]
            whole.append(span)
            if len(members)<=8 and span[1]-span[0]<=30:bounded.append(span)
    seconds={'candidate':length(inter(candidate_window,truth)),
             'whole_unit':cover(whole),'brute_force_bounded':cover(bounded),
             'structured':cover([g['source_s'] for g in groups]),
             'guard_eligible':cover([g['source_s'] for g in groups if g['prefilter']['approved']]),
             'after_cap':cover([g['source_s'] for g in discovery['eligible']])}
    return {'status':'provisional_machine_alignment_unreviewed','scored_remove_seconds':denominator,
            'reachable_seconds':seconds,'reachable_fraction':{k:v/denominator if denominator else None for k,v in seconds.items()},
            'bounded_enumeration_group_count':len(bounded),'definition':'union coverage by whole units/groups without intersection of scored KEEP; boundary bands ignored; not a proven joint-execution optimum'}
