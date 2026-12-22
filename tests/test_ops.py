import pytest
from setlist import parse, render, Song, Setlist
from ops import move, swap, remove, insert, replace, diff


def _load_fixture() -> str:
    with open('tests/fixtures/note.html', encoding='utf-8') as f:
        return f.read()


def _load_setlist() -> Setlist:
    return parse(_load_fixture())


def _format_count(html: str) -> int:
    """Считаем теги и атрибуты форматирования в HTML."""
    import re
    count = 0
    count += len(re.findall(r'<b\b', html))
    count += len(re.findall(r'<i\b', html))
    count += len(re.findall(r'<strong\b', html))
    count += len(re.findall(r'<em\b', html))
    count += len(re.findall(r'<u\b', html))
    count += len(re.findall(r'font-weight', html))
    count += len(re.findall(r'font-style', html))
    return count


def _song_blocks(song: Song) -> str:
    return song.header_html + song.body_html


# ---------- move ----------

def test_move_first_to_last():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = move(s, 0, len(s.songs) - 1)
    names = [x.name for x in result.songs]
    assert names[0] == orig_names[1]
    assert names[-1] == orig_names[0]
    assert names[1:-1] == orig_names[2:]


def test_move_last_to_first():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = move(s, len(s.songs) - 1, 0)
    names = [x.name for x in result.songs]
    assert names[0] == orig_names[-1]
    assert names[1:] == orig_names[:-1]


def test_move_middle():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = move(s, 5, 2)
    names = [x.name for x in result.songs]
    assert names[2] == orig_names[5]
    assert names[:2] == orig_names[:2]
    assert names[3:6] == orig_names[2:5]


def test_move_same_index_returns_copy():
    s = _load_setlist()
    result = move(s, 3, 3)
    assert result is not s
    assert [x.name for x in result.songs] == [x.name for x in s.songs]
    assert result.prefix == s.prefix
    assert result.gaps == s.gaps


def test_move_original_unchanged():
    s = _load_setlist()
    names_before = [x.name for x in s.songs]
    gaps_before = list(s.gaps)
    prefix_before = s.prefix
    move(s, 0, 1)
    assert [x.name for x in s.songs] == names_before
    assert s.gaps == gaps_before
    assert s.prefix == prefix_before


def test_move_prefix_gaps_unchanged():
    s = _load_setlist()
    result = move(s, 0, 2)
    assert result.prefix == s.prefix
    assert len(result.gaps) == len(s.gaps)


def test_move_blocks_preserved():
    s = _load_setlist()
    blocks_before = {_song_blocks(x) for x in s.songs}
    result = move(s, 1, 4)
    blocks_after = {_song_blocks(x) for x in result.songs}
    assert blocks_before == blocks_after


def test_move_render_round_trip():
    s = _load_setlist()
    result = move(s, 2, 7)
    reparsed = parse(render(result))
    assert [x.name for x in reparsed.songs] == [x.name for x in result.songs]


def test_move_format_count_unchanged():
    s = _load_setlist()
    before = _format_count(render(s))
    result = move(s, 0, len(s.songs) - 1)
    after = _format_count(render(result))
    assert before == after


def test_move_invalid_from():
    s = _load_setlist()
    with pytest.raises(IndexError):
        move(s, -1, 0)


def test_move_invalid_to():
    s = _load_setlist()
    with pytest.raises(IndexError):
        move(s, 0, len(s.songs))


# ---------- swap ----------

def test_swap_first_last():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = swap(s, 0, len(s.songs) - 1)
    names = [x.name for x in result.songs]
    assert names[0] == orig_names[-1]
    assert names[-1] == orig_names[0]
    assert names[1:-1] == orig_names[1:-1]


def test_swap_adjacent():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = swap(s, 3, 4)
    names = [x.name for x in result.songs]
    assert names[3] == orig_names[4]
    assert names[4] == orig_names[3]


def test_swap_same_index_returns_copy():
    s = _load_setlist()
    result = swap(s, 5, 5)
    assert result is not s
    assert [x.name for x in result.songs] == [x.name for x in s.songs]


def test_swap_original_unchanged():
    s = _load_setlist()
    names_before = [x.name for x in s.songs]
    swap(s, 0, 1)
    assert [x.name for x in s.songs] == names_before


def test_swap_prefix_gaps_unchanged():
    s = _load_setlist()
    result = swap(s, 1, 3)
    assert result.prefix == s.prefix
    assert result.gaps == s.gaps


def test_swap_blocks_preserved():
    s = _load_setlist()
    blocks_before = {_song_blocks(x) for x in s.songs}
    result = swap(s, 2, 8)
    blocks_after = {_song_blocks(x) for x in result.songs}
    assert blocks_before == blocks_after


def test_swap_render_round_trip():
    s = _load_setlist()
    result = swap(s, 1, 6)
    reparsed = parse(render(result))
    assert [x.name for x in reparsed.songs] == [x.name for x in result.songs]


def test_swap_format_count_unchanged():
    s = _load_setlist()
    before = _format_count(render(s))
    result = swap(s, 0, len(s.songs) - 1)
    after = _format_count(render(result))
    assert before == after


def test_swap_invalid_i():
    s = _load_setlist()
    with pytest.raises(IndexError):
        swap(s, -1, 0)


def test_swap_invalid_j():
    s = _load_setlist()
    with pytest.raises(IndexError):
        swap(s, 0, len(s.songs))


# ---------- remove ----------

def test_remove_first():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = remove(s, 0)
    names = [x.name for x in result.songs]
    assert names == orig_names[1:]
    assert len(result.songs) == len(s.songs) - 1


def test_remove_last():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = remove(s, len(s.songs) - 1)
    names = [x.name for x in result.songs]
    assert names == orig_names[:-1]


def test_remove_middle():
    s = _load_setlist()
    orig_names = [x.name for x in s.songs]
    result = remove(s, 5)
    names = [x.name for x in result.songs]
    assert names == orig_names[:5] + orig_names[6:]


def test_remove_original_unchanged():
    s = _load_setlist()
    names_before = [x.name for x in s.songs]
    remove(s, 2)
    assert [x.name for x in s.songs] == names_before


def test_remove_prefix_gaps():
    s = _load_setlist()
    result = remove(s, 1)
    assert result.prefix == s.prefix
    assert len(result.gaps) == len(result.songs)


def test_remove_render_round_trip():
    s = _load_setlist()
    result = remove(s, 3)
    reparsed = parse(render(result))
    assert [x.name for x in reparsed.songs] == [x.name for x in result.songs]


def test_remove_format_count_differs_by_removed_block():
    s = _load_setlist()
    removed_html = s.songs[0].header_html + s.songs[0].body_html
    removed_count = _format_count(removed_html)
    before = _format_count(render(s))
    result = remove(s, 0)
    after = _format_count(render(result))
    assert before - after == removed_count


def test_remove_invalid_index():
    s = _load_setlist()
    with pytest.raises(IndexError):
        remove(s, len(s.songs))


# ---------- insert ----------

def _test_song() -> Song:
    return Song(
        header_html='<div>-----</div><div>Тестовая песня 100</div><div>-----</div>',
        title_raw='Тестовая песня 100',
        name='Тестовая песня 100',
        body_html='<div><br></div>',
    )


def test_insert_first():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, 0, song)
    names = [x.name for x in result.songs]
    assert names[0] == 'Тестовая песня 100'
    assert names[1:] == [x.name for x in s.songs]


def test_insert_last():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, len(s.songs), song)
    names = [x.name for x in result.songs]
    assert names[-1] == 'Тестовая песня 100'
    assert names[:-1] == [x.name for x in s.songs]


def test_insert_middle():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, 3, song)
    names = [x.name for x in result.songs]
    assert names[3] == 'Тестовая песня 100'
    assert names[:3] == [x.name for x in s.songs][:3]
    assert names[4:] == [x.name for x in s.songs][3:]


def test_insert_original_unchanged():
    s = _load_setlist()
    names_before = [x.name for x in s.songs]
    insert(s, 0, _test_song())
    assert [x.name for x in s.songs] == names_before


def test_insert_prefix_gaps():
    s = _load_setlist()
    result = insert(s, 2, _test_song())
    assert result.prefix == s.prefix
    assert len(result.gaps) == len(result.songs)


def test_insert_render_round_trip():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, 1, song)
    reparsed = parse(render(result))
    assert [x.name for x in reparsed.songs] == [x.name for x in result.songs]


def test_insert_format_count_differs_by_added_block():
    s = _load_setlist()
    song = _test_song()
    added_count = _format_count(song.header_html + song.body_html)
    before = _format_count(render(s))
    result = insert(s, 0, song)
    after = _format_count(render(result))
    assert after - before == added_count


def test_insert_beginning_tail_preserved():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, 0, song)
    assert result.gaps[-1] == s.gaps[-1]


def test_insert_middle_tail_preserved():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, 3, song)
    assert result.gaps[-1] == s.gaps[-1]


def test_insert_end_tail_preserved():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, len(s.songs), song)
    assert result.gaps[-1] == s.gaps[-1]


def test_insert_beginning_round_trip():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, 0, song)
    reparsed = parse(render(result))
    assert [x.name for x in reparsed.songs] == [x.name for x in result.songs]


def test_insert_end_round_trip():
    s = _load_setlist()
    song = _test_song()
    result = insert(s, len(s.songs), song)
    reparsed = parse(render(result))
    assert [x.name for x in reparsed.songs] == [x.name for x in result.songs]


def test_insert_separator_same_as_others():
    s = _load_setlist()
    if not s.gaps:
        pytest.skip("No gaps in fixture")
    sep = s.gaps[0]
    song = _test_song()
    result = insert(s, 1, song)
    # The gap right after the inserted song should be sep
    assert result.gaps[1] == sep


def test_remove_last_tail_preserved():
    s = _load_setlist()
    result = remove(s, len(s.songs) - 1)
    assert result.gaps[-1] == s.gaps[-1]


# ---------- replace ----------

def test_replace_first():
    s = _load_setlist()
    new_song = _test_song()
    orig_names = [x.name for x in s.songs]
    result = replace(s, 0, new_song)
    names = [x.name for x in result.songs]
    assert names[0] == 'Тестовая песня 100'
    assert names[1:] == orig_names[1:]


def test_replace_last():
    s = _load_setlist()
    new_song = _test_song()
    orig_names = [x.name for x in s.songs]
    result = replace(s, len(s.songs) - 1, new_song)
    names = [x.name for x in result.songs]
    assert names[-1] == 'Тестовая песня 100'
    assert names[:-1] == orig_names[:-1]


def test_replace_middle():
    s = _load_setlist()
    new_song = _test_song()
    orig_names = [x.name for x in s.songs]
    result = replace(s, 4, new_song)
    names = [x.name for x in result.songs]
    assert names[4] == 'Тестовая песня 100'
    assert names[:4] == orig_names[:4]
    assert names[5:] == orig_names[5:]


def test_replace_original_unchanged():
    s = _load_setlist()
    names_before = [x.name for x in s.songs]
    replace(s, 2, _test_song())
    assert [x.name for x in s.songs] == names_before


def test_replace_prefix_gaps_unchanged():
    s = _load_setlist()
    result = replace(s, 1, _test_song())
    assert result.prefix == s.prefix
    assert result.gaps == s.gaps


def test_replace_render_round_trip():
    s = _load_setlist()
    new_song = _test_song()
    result = replace(s, 3, new_song)
    reparsed = parse(render(result))
    assert [x.name for x in reparsed.songs] == [x.name for x in result.songs]


def test_replace_format_count_differs():
    s = _load_setlist()
    old_count = _format_count(s.songs[0].header_html + s.songs[0].body_html)
    new_song = _test_song()
    new_count = _format_count(new_song.header_html + new_song.body_html)
    before = _format_count(render(s))
    result = replace(s, 0, new_song)
    after = _format_count(render(result))
    assert after - before == new_count - old_count


def test_replace_invalid_index():
    s = _load_setlist()
    with pytest.raises(IndexError):
        replace(s, len(s.songs), _test_song())


# ---------- diff ----------

def test_diff_no_changes():
    s = _load_setlist()
    assert diff(s, s) == "Без изменений"


def test_diff_move():
    s = _load_setlist()
    result = move(s, 0, 2)
    d = diff(s, result)
    assert "1. " in d and " -> 3" in d


def test_diff_remove():
    s = _load_setlist()
    result = remove(s, 0)
    d = diff(s, result)
    assert "(удален)" in d
