"""DART dimension parsing shared by the candidate scanners, independent of reports."""
import re

SEG='SegmentsAxis'
PROD='ProductsAndServicesAxis'
SC='SegmentConsolidationItemsAxis'
CON='ConsolidatedAndSeparateFinancialStatementsAxis'
CODES={'ifrs-full_Revenue','ifrs-full_RevenueFromContractsWithCustomers'}
ADJ={'MaterialReconcilingItemsMember','EliminationOfIntersegmentAmountsMember','UnallocatedAmountsMember'}
NS=re.compile(r'_(full_ifrs-depr|ifrs-full|dart|entity\d+|ifrs-smes|ifrs|dart-gcd|dei)_')


def parse(ctx):
    # Split on namespace boundaries, never on the first underscore inside an extension.
    tokens=NS.split(ctx)
    if len(tokens)%4!=1 or (len(tokens)==1 and '_' in ctx):
        raise ValueError(ctx)
    pairs=[]
    for i in range(1,len(tokens),4):
        ns,axis,mns,member=tokens[i:i+4]
        if not axis.endswith('Axis') or not member or '_full_ifrs-depr_' in member:
            raise ValueError(ctx)
        pairs.append((ns,axis,mns,member))
    return tokens[0],pairs
