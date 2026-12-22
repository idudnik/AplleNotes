import pytest
from setlist import parse, render, Song, Setlist


def _load_fixture() -> str:
    with open('tests/fixtures/note.html', encoding='utf-8') as f:
        return f.read()


def test_round_trip_real_html():
    html = _load_fixture()
    assert render(parse(html)) == html


def test_song_count_real_html():
    setlist = parse(_load_fixture())
    assert len(setlist.songs) == 19


def test_first_and_last_song_titles():
    setlist = parse(_load_fixture())
    assert setlist.songs[0].title_raw == 'А жизнь моя ска 129'
    assert setlist.songs[-1].title_raw == 'А в деревне 1234 123'


def test_different_separator_lengths_and_trailing_space():
    html = (
        '<div>prefix</div>'
        '<div>-----</div>'
        '<div>Song One 100</div>'
        '<div>-----</div>'
        '<div>body one</div>'
        '<div>----------</div>'
        '<div>Song Two 200</div>'
        '<div>---------- </div>'
        '<div>body two</div>'
        '<div>----------------- </div>'
        '<div>Song Three 300</div>'
        '<div>----------------- </div>'
        '<div>body three</div>'
    )
    setlist = parse(html)
    assert len(setlist.songs) == 3
    assert render(setlist) == html


def test_no_separators_round_trip():
    html = '<div>Some text</div><div>More text</div><div><br></div>'
    setlist = parse(html)
    assert len(setlist.songs) == 0
    assert setlist.prefix == html
    assert render(setlist) == html


def test_unclosed_separator_pair_raises():
    html = '<div>-----</div><div>Title only</div>'
    with pytest.raises(ValueError, match="Unclosed separator pair"):
        parse(html)

    html2 = '<div>-----</div>'
    with pytest.raises(ValueError, match="Unclosed separator pair"):
        parse(html2)


def test_gaps_between_songs():
    html = (
        '<div>pre</div>'
        '<div>-------</div>'
        '<div>Song A 100</div>'
        '<div>-------</div>'
        '<div>line A1</div>'
        '<div><br></div>'
        '<div><br></div>'
        '<div>-------</div>'
        '<div>Song B 200</div>'
        '<div>-------</div>'
        '<div>line B1</div>'
    )
    setlist = parse(html)
    assert len(setlist.songs) == 2
    assert setlist.gaps[0] == '<div><br></div><div><br></div>'
    assert setlist.gaps[1] == ''
    assert render(setlist) == html


def test_empty_line_between_open_and_title():
    html = (
        '<div>-------</div>'
        '<div><br></div>'
        '<div>Song With Gap 100</div>'
        '<div><br></div>'
        '<div>-------</div>'
        '<div>body</div>'
    )
    setlist = parse(html)
    assert len(setlist.songs) == 1
    assert setlist.songs[0].title_raw == 'Song With Gap 100'
    assert render(setlist) == html


def test_song_dataclass_fields():
    setlist = parse(_load_fixture())
    song = setlist.songs[0]
    assert isinstance(song, Song)
    assert song.header_html
    assert song.title_raw == 'А жизнь моя ска 129'
    assert song.name == song.title_raw
    assert song.body_html


def test_setlist_dataclass_fields():
    setlist = parse(_load_fixture())
    assert isinstance(setlist, Setlist)
    assert isinstance(setlist.prefix, str)
    assert isinstance(setlist.songs, list)
    assert isinstance(setlist.gaps, list)
    assert len(setlist.gaps) == len(setlist.songs)
