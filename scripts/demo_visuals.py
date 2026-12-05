"""Exportable diagrams and data quality figures for the initial walkthrough."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.ticker import MaxNLocator, PercentFormatter

NAVY='#17324D'
BLUE='#E8F1FA'
GREEN='#E7F3EC'
AMBER='#FFF1D8'
GRAY='#F0F3F6'


def box(ax,x,y,w,h,title,body,color=BLUE):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.012',
        facecolor=color,edgecolor='#A4B5C4',linewidth=1.2))
    ax.text(x+w/2,y+h-.035,title,ha='center',va='top',fontsize=11,fontweight='bold',color=NAVY)
    ax.text(x+w/2,y+h/2-.023,body,ha='center',va='center',fontsize=9.5,color=NAVY,linespacing=1.5)


def arrow(ax,start,end,label=None,dashed=False):
    ax.add_patch(FancyArrowPatch(start,end,arrowstyle='-|>',mutation_scale=13,
        linewidth=1.3,color='#607D8B',linestyle='--' if dashed else '-'))
    if label:
        ax.text((start[0]+end[0])/2,(start[1]+end[1])/2+.015,label,
                ha='center',va='bottom',fontsize=8.5,color='#455A64',backgroundcolor='white')


def save(fig,folder,name):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    fig.savefig(folder/(name+'.png'),dpi=180,bbox_inches='tight',facecolor='white')
    svg = folder/(name+'.svg')
    with plt.rc_context({'svg.hashsalt': name}):
        fig.savefig(svg,bbox_inches='tight',facecolor='white',metadata={'Date': None})
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines())+'\n',
                   encoding='utf-8')


def architecture(folder):
    fig,ax=plt.subplots(figsize=(15,8));ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
    fig.suptitle('Where originals, MongoDB processing and SQL analysis live',
                 fontsize=19,fontweight='bold',color=NAVY,y=.98)
    xs=[.025,.275,.525,.775];w=.2;h=.18
    rows=[(.70,[('BLS + O*NET files','data/downloads/\ndata/raw/'),
                 ('PostgreSQL raw.*','Original cells as TEXT\nFile + release provenance'),
                 ('SQL reference cleaning','Numbers, NULLs, suppression\nSOC + skill examples'),
                 ('PostgreSQL clean.*','Official metro benchmarks\nOccupations + skill references')]),
          (.405,[('Same Headcount files','251 original JSON pages\nAll query occurrences retained'),
                   ('Python + staging.*','Deterministic selection\nArrays flattened, versions kept'),
                   ('SQL + entity resolution','Typed child relations\nSource-linked ad groups'),
                   ('PostgreSQL serving.*','2,815 analysis ad groups\nBLS + O*NET integrations')]),
          (.11,[('Same Headcount files','Original wrappers unchanged\nSHA-256 inventory'),
                 ('MongoDB raw_pages','251 immutable page payloads\nManifest + checkpoint retained'),
                 ('MongoDB aggregation','Unwind, sort pointers, group\nNormalize fields, dates + cents'),
                 ('MongoDB clean_*','3,705 job summaries\n27,771 salary-range documents')])]
    for ri,(y,items) in enumerate(rows):
        for col,(title,body) in enumerate(items):
            box(ax,xs[col],y,w,h,title,body,
                GRAY if col==0 else GREEN if col==3 else BLUE)
            if col<3:arrow(ax,(xs[col]+w+.014,y+h/2),(xs[col+1]-.014,y+h/2))
    arrow(ax,(.875,.69),(.875,.60),'join by SOC + metro')
    ax.text(.5,.34,'MongoDB and PostgreSQL processing are reconciled against the same source files.',
            ha='center',fontsize=11,color=NAVY)
    ax.text(.5,.305,'The MongoDB outputs are not claimed as the upstream input of the existing SQL pipeline.',
            ha='center',fontsize=9.5,color='#526779')
    ax.text(.5,.025,'Raw JSON remains semi-structured. Relational derivatives remain valid and useful for integration.',
            ha='center',fontsize=11,color=NAVY)
    save(fig,folder,'storage_workflow');return fig


def relational_schema(folder):
    fig,ax=plt.subplots(figsize=(15,9));ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
    fig.suptitle('Headcount analysis schema: preserve each relation\'s grain',
                 fontsize=19,fontweight='bold',color=NAVY,y=.98)
    box(ax,.36,.70,.28,.19,'clean.postings','3,705 provider job records\nKey: batch_id + job_id\nRole, SOC, company, text',GREEN)
    box(ax,.025,.70,.25,.19,'BLS reference','Area + SOC benchmark\nEmployment + wage median\nNullable match',BLUE)
    box(ax,.725,.70,.25,.19,'O*NET reference','Occupation + software examples\nJoin through mapped onet_soc\nDirect / proxy labels',BLUE)
    box(ax,.025,.365,.25,.20,'clean.posting_locations','21,335 location entries\nKey: job + location_index\nCountry, state, source / BLS metro',GREEN)
    box(ax,.725,.365,.25,.20,'clean.source_postings','19,157 source listings\nKey: job + posting_index\nSource ID, city, status, pay state',GREEN)
    box(ax,.025,.035,.25,.20,'clean.posting_skills','15,817 job-skill links\nKey: job + skill\nOne dictionary mention per job',GREEN)
    box(ax,.36,.035,.28,.20,'clean.job_entities','3,705 membership links\njob_id -> entity_id\n2,815 source-linked ad groups',AMBER)
    box(ax,.725,.035,.25,.20,'clean.pay_ranges','27,771 source money ranges\nKey: job + posting + money_index\nDecimal dollars + quality flags',GREEN)
    arrow(ax,(.275,.795),(.35,.795),'SOC + metro',True)
    arrow(ax,(.725,.795),(.65,.795),'O*NET-SOC',True)
    arrow(ax,(.36,.72),(.16,.58),'1 : many')
    arrow(ax,(.64,.72),(.85,.58),'1 : many')
    ax.plot([.39,.31,.31],[.70,.64,.29],color='#607D8B',linewidth=1.3)
    arrow(ax,(.31,.29),(.15,.25))
    ax.text(.322,.46,'1 : many',rotation=90,fontsize=8.5,color='#455A64',va='center')
    ax.plot([.62,.68,.68],[.70,.64,.14],color='#607D8B',linewidth=1.3)
    arrow(ax,(.68,.14),(.653,.14))
    ax.text(.692,.43,'1 : 1 membership',rotation=90,fontsize=8.5,color='#455A64',va='center')
    arrow(ax,(.85,.35),(.85,.25),'1 : many')
    ax.text(.50,.49,'A job can have many locations,\nsource listings and pay ranges.',ha='center',va='center',
            fontsize=12,color=NAVY,linespacing=1.5)
    ax.text(.50,.365,'Count distinct ad groups for analysis.\nDo not count expanded child rows as jobs.',
            ha='center',fontsize=11,color=NAVY,linespacing=1.5)
    save(fig,folder,'relational_schema');return fig


def cleaning_counts(folder,occurrences,provider_jobs,ad_groups):
    fig,ax=plt.subplots(figsize=(11,5.7))
    labels=['Raw query\noccurrences','Selected provider\njob IDs','Source-linked\nanalysis ad groups']
    values=[occurrences,provider_jobs,ad_groups]
    bars=ax.bar(labels,values,color=['#799AB8','#397BA9','#328065'],width=.6)
    ax.bar_label(bars,labels=[f'{v:,}' for v in values],padding=8,fontsize=14,fontweight='bold')
    ax.set_ylim(0,max(values)*1.20);ax.set_ylabel('Records at the stated grain')
    ax.set_title('Two levels of duplicate handling',loc='left',fontsize=17,fontweight='bold',pad=18)
    ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    fig.text(.12,.005,'Original pages remain intact. These stages use different counting units; none is a national vacancy total.',
             fontsize=10,color='#526779')
    fig.tight_layout();save(fig,folder,'cleaning_counts');return fig


def quality_figure(title, subtitle, note, *, height=5.7):
    fig = plt.figure(figsize=(12, height), facecolor='white')
    fig.text(.035, .96, title, va='top', fontsize=19, fontweight='bold', color=NAVY)
    fig.text(.035, .887, subtitle, va='top', fontsize=10.5, color='#526779')
    fig.text(.035, .035, note, va='bottom', fontsize=9, color='#526779', linespacing=1.45)
    return fig


def style_panel(ax, title, xlabel):
    ax.set_title(title, loc='left', fontsize=12, fontweight='bold', color=NAVY, pad=11)
    ax.set_xlabel(xlabel, fontsize=10, color=NAVY, labelpad=9)
    ax.spines[['top', 'right', 'left']].set_visible(False)
    ax.spines['bottom'].set_color('#a5b4c2')
    ax.tick_params(length=0, labelcolor=NAVY, labelsize=9)
    ax.set_axisbelow(True)
    ax.grid(axis='x', color='#e2e9ef', linewidth=.8)


def cleaned_cohort(folder, roles):
    ordered = roles.sort_values(['ad_groups', 'role']).reset_index(drop=True)
    labels = {
        'ai product manager': 'AI product manager',
        'ai research scientist': 'AI research scientist',
        'data / bi analyst': 'Data / BI analyst',
        'data engineer': 'Data engineer',
        'data scientist': 'Data scientist',
        'ml / ai engineer': 'ML / AI engineer',
    }
    fig = quality_figure(
        'Role composition and evidence in the cleaned ad cohort',
        f'{ordered.ad_groups.sum():,} source-linked ad groups from the ten-state Headcount snapshot',
        'Panel B uses the full ad-group count for each role as its denominator. Evidence categories can overlap.\n'
        'Comparable pay requires an eligible annual USD range linked to a BLS benchmark within the sampled-state metro footprint.\n'
        'Sources: Headcount Labs, November 2026 snapshot, and BLS OEWS, May 2025.',
        height=6.2,
    )
    ax = fig.add_axes([.19, .24, .30, .52])
    evidence = fig.add_axes([.55, .24, .41, .52], sharey=ax)
    y = ordered.index
    bars = ax.barh(y, ordered.ad_groups, height=.54, color='#2D678D')
    ax.bar_label(bars, labels=[f'{n:,}' for n in ordered.ad_groups], padding=5, fontsize=9, color=NAVY)
    ax.set_yticks(y, ordered.role.map(labels))
    ax.set_xlim(0, ordered.ad_groups.max() * 1.18)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    style_panel(ax, 'A  Ad groups by role', 'Distinct ad groups')
    style_panel(evidence, 'B  Evidence available by role', 'Share of ad groups in role')
    series = [
        ('with_description', 'Known description', '#2D678D', 'o', .16),
        ('with_skill_mention', 'Dictionary skill mention', '#17776B', 's', 0),
        ('with_comparable_pay', 'Comparable pay', '#A34B26', 'D', -.16),
    ]
    for column, label, color, marker, offset in series:
        pct = 100 * ordered[column] / ordered.ad_groups
        evidence.scatter(pct, y + offset, s=38, marker=marker, color=color, label=label, zorder=3)
        if column == 'with_comparable_pay':
            for value, row in zip(pct, y):
                evidence.annotate(f'{value:.0f}%', (value, row + offset), xytext=(-8, 0),
                                  textcoords='offset points', va='center', ha='right',
                                  fontsize=9, color=color)
    evidence.tick_params(labelleft=False)
    evidence.set_xlim(0, 105)
    evidence.set_xticks(range(0, 101, 20))
    evidence.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    handles, labels = evidence.get_legend_handles_labels()
    fig.legend(handles, labels, loc='center right', bbox_to_anchor=(.96, .827), ncol=3,
               frameon=False, fontsize=8.8, columnspacing=1.2, handletextpad=.45)
    save(fig, folder, 'cleaned_ad_cohort')
    return fig


def pay_range_quality(folder, quality):
    eligible = int(quality.get('annual_usd_valid', 0))
    total = int(quality.sum())
    excluded = total - eligible
    reasons = {
        'nonannual_or_unknown_period': 'Nonannual or unknown period',
        'incomplete_or_invalid_range': 'Incomplete or invalid bounds',
        'non_usd_or_unknown_currency': 'Other or unknown currency',
        'unverified_pay_state': 'Unverified pay field',
        'outlier_review': 'Outside annual review bounds',
    }
    failures = quality.drop('annual_usd_valid', errors='ignore').sort_values()
    fig = quality_figure(
        'Salary range eligibility after cleaning',
        f'{total:,} source money entries evaluated using the annual USD comparison rules',
        'Each entry receives its first applicable quality reason. Source ranges can repeat across listings.\n'
        'Eligibility at this step precedes listing, location and BLS checks. Source: Headcount Labs, November 2026 snapshot.',
    )
    ax = fig.add_axes([.065, .25, .29, .49])
    ax.barh([0], [eligible], color='#17776B', height=.44)
    ax.barh([0], [excluded], left=[eligible], color='#DCE5ED', height=.44)
    ax.text(eligible / 2, 0, f'{eligible / total:.1%}', va='center', ha='center',
            color='white', fontsize=12, fontweight='bold')
    ax.set_ylim(-.52, .65)
    ax.text(0, .94, f'{eligible:,} eligible', transform=ax.transAxes,
            va='top', fontsize=11, color='#17776B', fontweight='bold')
    ax.text(0, .15, f'{excluded:,} outside the annual USD cohort', transform=ax.transAxes,
            va='top', fontsize=9, color=NAVY)
    ax.set_xlim(0, total)
    ax.set_title('A  All cleaned money entries', loc='left', fontsize=12, fontweight='bold', color=NAVY, pad=15)
    ax.set_axis_off()
    details = fig.add_axes([.61, .25, .34, .49])
    bars = details.barh([reasons.get(key, key) for key in failures.index], failures.values,
                        color='#657F9A', height=.56)
    details.bar_label(bars, labels=[f'{n:,}' for n in failures], padding=5, fontsize=9, color=NAVY)
    details.set_xlim(0, max(failures.max(), 1) * 1.23 if len(failures) else 1)
    details.xaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    style_panel(details, 'B  Why entries missed the eligibility rules', 'Source money entries')
    save(fig, folder, 'cleaned_pay_range_quality')
    return fig


def geography_coverage(folder, location_counts, ad_geography):
    statuses = {
        'verified_code': 'Verified BLS metro code',
        'no_metro_code': 'No eligible metro code',
        'code_not_in_bls_vintage': 'Code absent from BLS release',
        'non_us_or_unknown_country': 'Non-U.S. or unknown country',
    }
    ordered = location_counts.reindex(statuses, fill_value=0).iloc[::-1]
    rows = ad_geography.set_index('metro_bucket').reindex(['Multiple', 'One', 'Zero'], fill_value=0)
    n_locations, n_ads = int(ordered.sum()), int(rows.all_verified.sum())
    fig = quality_figure(
        'From cleaned location entries to usable metro links',
        'Location validation and ad-level geography use different counting units',
        'A verified code occurs in the May 2025 BLS metro reference. Panel B counts each ad group once in each series.\n'
        'The queried-state filter requires a location in a sampled state within that metro. Sources: Headcount Labs and BLS OEWS.',
    )
    ax = fig.add_axes([.21, .26, .26, .48])
    pct = 100 * ordered / n_locations
    bars = ax.barh(ordered.index.map(statuses), pct, color=['#9EB0C1'] * 3 + ['#2D678D'], height=.52)
    ax.bar_label(bars, labels=[f'{n:,} ({p:.1f}%)' for n, p in zip(ordered, pct)],
                 padding=4, fontsize=8.7, color=NAVY)
    ax.set_xlim(0, 116)
    ax.set_xticks(range(0, 101, 25))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    style_panel(ax, f'A  Location entries  (n={n_locations:,})', 'Share of location entries')
    ad_ax = fig.add_axes([.61, .26, .33, .48])
    y = range(len(rows))
    for column, label, offset, color in [
        ('all_verified', 'All verified metros', -.15, '#2D678D'),
        ('queried_state_only', 'Verified links within queried states', .15, '#17776B'),
    ]:
        values = 100 * rows[column] / n_ads
        bars = ad_ax.barh([i + offset for i in y], values, color=color, height=.25, label=label)
        ad_ax.bar_label(bars, labels=[f'{n:,}' for n in rows[column]], padding=4, fontsize=8.7, color=NAVY)
    ad_ax.set_yticks(list(y), rows.index)
    ad_ax.set_xlim(0, 100)
    ad_ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    style_panel(ad_ax, f'B  Linked metros per ad  (n={n_ads:,})', 'Share of ad groups')
    handles, labels = ad_ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc='center right', bbox_to_anchor=(.94,.825),
               ncol=2, frameon=False, fontsize=8.7)
    save(fig, folder, 'cleaned_metro_coverage')
    return fig
