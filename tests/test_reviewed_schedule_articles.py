"""D-185: a schedule printed as a table of Articles (the Limitation Act 1908's First Schedule) read from page readings.

Grid rows of kind `article` with lettered labels and printed note markers; rows sharing their first block; cells that
are exact pieces of a block holding two rows' cells; Division and Part headings opened under an explicit parent; and
the failures each rule exists to refuse.
"""
import pytest

from nizam.corpus.segment import (reviewed_container_shape_ok, reviewed_container_text_ok, reviewed_grid_row_shape_ok,
                                  segment)


def b(i, text, page=1, y=100.):
    return dict(id=i, text=text, page_no=page, x0=72., x1=500., y0=y, page_height=842.)


# a body Part, its section, then the schedule: heading, Division, two Parts, rows
BLOCKS = [
    b(1, 'PART I\nPRELIMINARY'),
    b(2, '1. Short title.—This Act may be called the Test Act.'),
    b(10, 'THE FIRST SCHEDULE', 2),
    b(11, 'FIRST DIVISION : SUITS', 2),
    b(12, 'Part I.—Thirty days.', 2),
    b(20, '1.— To contest an award.', 2),
    b(21, 'Thirty days ..', 2),
    b(22, 'When notice of the award is delivered.', 2),
    b(13, '1[Part IV.—One year].', 2),
    # two rows' first cells in one block, the second opened after the period filler '..' on the same line
    b(30, '10.—For arrears of rent .. 11.—', 2),
    b(31, 'By a vendor of property.', 2),
    b(32, '1[One year]', 2),
    b(33, '1[One year]', 2),
    # one block holding the time cells of both rows
    b(34, 'When the arrears become due.\nThe time fixed for completing the sale.', 2),
    b(40, '3[11A.—By a person against whom an order has been made.', 2),
    b(41, 'One year ..', 2),
    b(42, 'The date of the order.]', 2),
    b(14, 'SECOND DIVISION : APPEALS', 3),
    b(50, '2150.—Under the Code of Criminal Procedure.', 3),     # superscript note 2 glued to Article 150
    b(51, 'Sixty days .. The date of the sentence.', 3),
]
CONTAINERS = [
    dict(source_block_id=11, kind='division', label='FIRST DIVISION', heading='SUITS', parent_block_id=10, apparatus=[]),
    dict(source_block_id=12, kind='part', label='I', heading='Thirty days.', parent_block_id=11, apparatus=[]),
    dict(source_block_id=13, kind='part', label='IV', heading='One year', parent_block_id=11, apparatus=['1[', ']']),
    dict(source_block_id=14, kind='division', label='SECOND DIVISION', heading='APPEALS', parent_block_id=10,
         apparatus=[]),
]
ROWS = [
    dict(source_block_id=20, source_prefix='1.— To contest', label='1', kind='article', parent_block_id=12,
         cells=[[20], [21], [22]]),
    dict(source_block_id=30, source_prefix='10.—For arrears of rent', label='10', kind='article', parent_block_id=13,
         cells=[[30], [32], [{'block': 34, 'text': 'When the arrears become due.'}]]),
    dict(source_block_id=30, source_prefix='11.—', label='11', kind='article', parent_block_id=13,
         cells=[[30, 31], [33], [{'block': 34, 'text': 'The time fixed for completing the sale.'}]]),
    dict(source_block_id=40, source_prefix='3[11A.—By a person', label='11A', kind='article', marker='3[',
         parent_block_id=13, cells=[[40], [41], [42]]),
    dict(source_block_id=50, source_prefix='2150.—Under the Code', label='150', kind='article', marker='2',
         parent_block_id=14, cells=[[50], [51]]),
]


def build(rows=ROWS, containers=CONTAINERS, **extra):
    ov = {'source_schedule_heading_blocks': [10], 'source_reviewed_containers': containers,
          'source_reviewed_grid_rows': rows, **extra}
    return segment(BLOCKS, structural_overrides=ov)


def by_path(seg):
    out = {}

    def walk(n, path):
        for c in n.children:
            p = path + (f'{c.kind}:{c.label}',)
            out[p] = c
            walk(c, p)
    walk(seg.root, ())
    return out


def test_rows_are_articles_under_their_printed_division_and_part():
    seg = build()
    nodes = by_path(seg)
    sched = ('schedule:FIRST SCHEDULE',)
    art1 = nodes[sched + ('division:FIRST DIVISION', 'part:I', 'article:1')]
    assert art1.text_parts == ['To contest an award.', 'Thirty days ..', 'When notice of the award is delivered.']
    part4 = sched + ('division:FIRST DIVISION', 'part:IV')
    assert nodes[part4].heading == 'One year'
    # each starting point stays with its own row, the shared block split exactly where the second row begins
    assert nodes[part4 + ('article:10',)].text_parts[-1] == 'When the arrears become due.'
    assert nodes[part4 + ('article:11',)].text_parts == ['By a vendor of property.', '1[One year]',
                                                         'The time fixed for completing the sale.']
    assert nodes[part4 + ('article:10',)].text_parts[0] == 'For arrears of rent ..'
    # a lettered label, its insertion marker taken off with the label; a glued note number likewise
    assert nodes[part4 + ('article:11A',)].text_parts[0] == 'By a person against whom an order has been made.'
    a150 = nodes[sched + ('division:SECOND DIVISION', 'article:150')]
    assert a150.text_parts == ['Under the Code of Criminal Procedure.', 'Sixty days .. The date of the sentence.']


def test_the_schedule_with_divisions_is_the_acts_own_not_a_unit_of_its_last_body_part():
    seg = build()
    top = [(c.kind, c.label) for c in seg.root.children]
    assert ('schedule', 'FIRST SCHEDULE') in top
    assert all(c.kind != 'schedule' for c in next(c for c in seg.root.children if c.kind == 'part').children)


def test_reviewed_articles_are_not_retyped_as_clauses():
    kinds = [n.kind for n in seg_flat(build()) if n.label in ('1', '10', '11', '11A', '150') and n.kind != 'section']
    assert kinds and set(kinds) == {'article'}


def seg_flat(seg):
    return list(by_path(seg).values())


def test_pieces_that_do_not_tile_their_block_fail_closed():
    rows = [dict(r) for r in ROWS]
    rows[2] = dict(rows[2], cells=[[30, 31], [33], [{'block': 34, 'text': 'The time fixed'}]])   # a word dropped
    with pytest.raises(ValueError, match='tile'):
        build(rows)


def test_a_block_whole_in_one_row_cannot_be_a_piece_in_another():
    rows = [dict(r) for r in ROWS]
    rows[0] = dict(rows[0], cells=[[20], [21], [22, 34]])
    with pytest.raises(ValueError):
        build(rows)


def test_label_eleven_never_matches_eleven_a_and_markers_are_read_not_inferred():
    good = ROWS[3]
    assert reviewed_grid_row_shape_ok(good)
    assert not reviewed_grid_row_shape_ok(dict(good, label='11'))                  # '3[11A.' is not Article 11
    assert not reviewed_grid_row_shape_ok({k: v for k, v in good.items() if k != 'marker'})   # marker must be named
    assert not reviewed_grid_row_shape_ok(dict(good, kind='clause'))               # a lettered serial only as article
    assert not reviewed_grid_row_shape_ok(dict(ROWS[4], marker='5'))               # the glued note is '2'


def test_a_container_prints_its_label_and_heading_and_nothing_but_named_apparatus():
    assert all(reviewed_container_shape_ok(c) for c in CONTAINERS)
    assert reviewed_container_text_ok(CONTAINERS[2], '1[Part IV.—One year].')
    assert not reviewed_container_text_ok(dict(CONTAINERS[2], apparatus=[]), '1[Part IV.—One year].')
    assert not reviewed_container_text_ok(CONTAINERS[1], 'Part I.—Thirty days. 5. A row printed here')
    assert not reviewed_container_shape_ok(dict(CONTAINERS[0], label='FIRST PART'))
    bad = [dict(c) for c in CONTAINERS]
    bad[1] = dict(bad[1], heading='Ninety days.')
    with pytest.raises(ValueError, match='not printed as read'):
        build(containers=bad)


def test_a_heading_over_two_blocks_takes_its_continuation():
    blocks = [b(10, 'THE FIRST SCHEDULE'), b(11, 'FIRST DIVISION : SUITS'), b(12, 'Part X.—Sixty'), b(13, 'years.'),
              b(20, '147.— By a mortgagor for foreclosure.'), b(21, 'Sixty years'), b(22, 'When the money is due.')]
    ov = {'source_schedule_heading_blocks': [10],
          'source_reviewed_containers': [
              dict(source_block_id=11, kind='division', label='FIRST DIVISION', heading='SUITS', parent_block_id=10,
                   apparatus=[]),
              dict(source_block_id=12, kind='part', label='X', heading='Sixty years.', parent_block_id=11,
                   apparatus=[], continued_block_id=13)],
          'source_reviewed_grid_rows': [dict(source_block_id=20, source_prefix='147.— By a mortgagor', label='147',
                                             kind='article', parent_block_id=12, cells=[[20], [21], [22]])]}
    seg = segment(blocks, structural_overrides=ov)
    part = next(n for n in seg_flat(seg) if n.kind == 'part')
    assert part.heading == 'Sixty years.' and [c.label for c in part.children] == ['147']
    assert part.children[0].text_parts == ['By a mortgagor for foreclosure.', 'Sixty years', 'When the money is due.']


def test_header_piece_of_a_cell_block_is_set_aside_not_served():
    blocks = BLOCKS + [b(60, 'years—contd.\n1[One year]', 2), b(61, '12.— For the price of lodging.', 2),
                       b(62, 'When the price becomes payable.', 2)]
    rows = ROWS + [dict(source_block_id=61, source_prefix='12.— For the price', label='12', kind='article',
                        parent_block_id=13, cells=[[61], [{'block': 60, 'text': '1[One year]'}], [62]])]
    ov = {'source_schedule_heading_blocks': [10], 'source_reviewed_containers': CONTAINERS,
          'source_reviewed_grid_rows': rows,
          'source_reviewed_grid_apparatus': [{'block': 60, 'text': 'years—contd.'}]}
    seg = segment(blocks, structural_overrides=ov)
    a12 = next(n for n in seg_flat(seg) if n.kind == 'article' and n.label == '12')
    assert a12.text_parts == ['For the price of lodging.', '1[One year]', 'When the price becomes payable.']
    with pytest.raises(ValueError, match='tile'):
        segment(blocks, structural_overrides={**ov, 'source_reviewed_grid_apparatus': [{'block': 60, 'text': 'years'}]})


def test_a_rows_first_block_gives_its_trailing_words_to_a_later_column():
    # 29 Nov (D-186): doc 4237 p20 prints '24.—For compensation for libel. When the libel is published.' in one block,
    # its period set apart between the two cells; the starting point is the row's third cell, in column order
    blocks = BLOCKS + [b(70, '24.—For compensation for libel. When the libel\nis published.', 2),
                       b(71, '1[One year] ..', 2)]
    row = dict(source_block_id=70, source_prefix='24.—For compensation', label='24', kind='article',
               parent_block_id=13, cells=[[70], [71], [{'block': 70, 'text': 'When the libel\nis published.'}]])
    assert reviewed_grid_row_shape_ok(row)
    ov = {'source_schedule_heading_blocks': [10], 'source_reviewed_containers': CONTAINERS,
          'source_reviewed_grid_rows': ROWS + [row]}
    a24 = next(n for n in seg_flat(segment(blocks, structural_overrides=ov)) if n.kind == 'article' and n.label == '24')
    assert a24.text_parts == ['For compensation for libel.', '1[One year] ..', 'When the libel is published.']
    # the piece must be the block's LAST words: words from its middle are refused, not moved
    mid = dict(row, cells=[[70], [71], [{'block': 70, 'text': 'for libel.'}]])
    with pytest.raises(ValueError, match='trailing'):
        segment(blocks, structural_overrides={**ov, 'source_reviewed_grid_rows': ROWS + [mid]})
    # never in the first column, and never twice
    assert not reviewed_grid_row_shape_ok(dict(row, cells=[[70, {'block': 70, 'text': 'is published.'}], [71]]))
    assert not reviewed_grid_row_shape_ok(dict(row, cells=[[70], [{'block': 70, 'text': 'When the libel'}],
                                                           [{'block': 70, 'text': 'is published.'}]]))


def test_a_part_heading_leading_a_rows_block_opens_the_part_then_the_row():
    # D-186: doc 4006 p20 prints 'Part V.– Two Years' and '32.– Against one who ...' in one block
    blocks = BLOCKS + [b(80, 'Part V.–\nTwo Years\n32.– Against one who perverts property.', 2),
                       b(81, 'Two years. When the perversion first becomes known.', 2),
                       b(82, '33.– Under the Legal Representatives Act.', 2),
                       b(83, 'Two years. When the wrong is done.', 2)]
    pv = dict(source_block_id=80, kind='part', label='V', heading='Two Years', parent_block_id=11, apparatus=[],
              text='Part V.–\nTwo Years')
    rows = ROWS + [dict(source_block_id=80, source_prefix='32.– Against one', label='32', kind='article',
                        parent_block_id=80, cells=[[80], [81]]),
                   dict(source_block_id=82, source_prefix='33.– Under the', label='33', kind='article',
                        parent_block_id=80, cells=[[82], [83]])]
    ov = {'source_schedule_heading_blocks': [10], 'source_reviewed_containers': CONTAINERS + [pv],
          'source_reviewed_grid_rows': rows}
    nodes = seg_flat(segment(blocks, structural_overrides=ov))
    part5 = next(n for n in nodes if n.kind == 'part' and n.label == 'V')
    assert part5.heading == 'Two Years' and part5.parent.label == 'FIRST DIVISION'
    assert [c.label for c in part5.children] == ['32', '33']
    assert part5.children[0].text_parts == ['Against one who perverts property.',
                                            'Two years. When the perversion first becomes known.']
    # the piece must be the block's lead and print only the label and heading
    with pytest.raises(ValueError):
        segment(blocks, structural_overrides={**ov, 'source_reviewed_containers': CONTAINERS + [
            dict(pv, text='Part V.–\nTwo Years\n32.– Against')]})
    with pytest.raises(ValueError):
        segment(blocks, structural_overrides={**ov, 'source_reviewed_containers': CONTAINERS + [
            dict(pv, heading='Three Years', text='Part V.–\nTwo Years')]})


def test_a_contents_row_for_a_body_section_is_not_lost_to_a_schedule_article_of_the_same_number():
    # D-186: the Punjab copy's contents prints 'Sections 30-32 [Repealed]'; once the First Schedule's Articles 30-32 were
    # read as articles, the label match saw two candidates and the rows went unmatched (contents agreement 0.909)
    toc = ([b(900, "CONTENTS", 1), b(901, "1. [Repealed]", 1)]
           + [b(901 + n, f"{n}. Heading number {n}.", 1) for n in range(2, 12)])
    body = [b(950 + n, f"{n}. Heading number {n}. Some enacted text here.", 1) for n in range(2, 12)]
    blocks = toc + BLOCKS[:2] + body + BLOCKS[2:]
    ov = {'source_schedule_heading_blocks': [10], 'source_reviewed_containers': CONTAINERS,
          'source_reviewed_grid_rows': ROWS}
    seg = segment(blocks, structural_overrides=ov)
    row = next(e for e in seg.toc_entries if e['label'] == '1')
    assert row['node'] is not None and row['node'].kind == 'section' and row['method'] == 'label'
