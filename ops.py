"""Операции над программой выступления (Setlist)."""

from setlist import Setlist, Song


def _copy(setlist: Setlist) -> Setlist:
    """Вернуть равную копию Setlist (новые объекты, те же Song и строки)."""
    return Setlist(
        prefix=setlist.prefix,
        songs=list(setlist.songs),
        gaps=list(setlist.gaps),
    )


def _check_index(setlist: Setlist, index: int) -> None:
    if not 0 <= index < len(setlist.songs):
        raise IndexError(
            f"Индекс {index} вне диапазона песен (0..{len(setlist.songs) - 1})"
        )


def move(setlist: Setlist, from_index: int, to_index: int) -> Setlist:
    """Перенести песню с from_index на to_index. Остальные сдвигаются."""
    _check_index(setlist, from_index)
    _check_index(setlist, to_index)
    if from_index == to_index:
        return _copy(setlist)
    result = _copy(setlist)
    song = result.songs.pop(from_index)
    result.songs.insert(to_index, song)
    # Удаляем gap на позиции from_index и вставляем пустой на to_index.
    # Это сохраняет инвариант len(gaps) == len(songs). Gap, который был
    # между перемещаемой песней и её бывшим соседом, теряется.
    result.gaps.pop(from_index)
    result.gaps.insert(to_index, "")
    return result


def swap(setlist: Setlist, i: int, j: int) -> Setlist:
    """Поменять две песни местами."""
    _check_index(setlist, i)
    _check_index(setlist, j)
    if i == j:
        return _copy(setlist)
    result = _copy(setlist)
    result.songs[i], result.songs[j] = result.songs[j], result.songs[i]
    return result


def remove(setlist: Setlist, index: int) -> Setlist:
    """Удалить песню по индексу.

    Если удаляется последняя песня, удаляем gaps[index - 1], чтобы
    хвост заметки (последний gap) сохранился. В остальных случаях
    удаляем gaps[index] вместе с songs[index].
    """
    _check_index(setlist, index)
    result = _copy(setlist)
    n = len(result.songs)
    if index == n - 1:
        result.gaps.pop(index - 1)
    else:
        result.gaps.pop(index)
    result.songs.pop(index)
    return result


def insert(setlist: Setlist, index: int, song: Song) -> Setlist:
    """Вставить песню на позицию index.

    В gaps вставляем копию разделителя sep = gaps[0] (если gaps пуст, sep = '').
    Позиция вставки в gaps: min(index, len(songs) - 1), чтобы хвост заметки
    (последний элемент gaps) оставался последним. Если songs пуст, gaps = [sep].
    """
    if not 0 <= index <= len(setlist.songs):
        raise IndexError(
            f"Индекс {index} вне диапазона для вставки (0..{len(setlist.songs)})"
        )
    result = _copy(setlist)
    sep = result.gaps[0] if result.gaps else ""
    n = len(result.songs)
    if n == 0:
        result.gaps = [sep]
    else:
        gap_pos = min(index, n - 1)
        result.gaps.insert(gap_pos, sep)
    result.songs.insert(index, song)
    return result


def replace(setlist: Setlist, index: int, new_song: Song) -> Setlist:
    """Заменить блок песни на блок другой песни (Song)."""
    _check_index(setlist, index)
    result = _copy(setlist)
    result.songs[index] = new_song
    return result


def diff(old: Setlist, new: Setlist) -> str:
    """Сравнить порядок песен по Song.name."""
    old_names = [s.name for s in old.songs]
    new_names = [s.name for s in new.songs]

    if old_names == new_names:
        return "Без изменений"

    old_name_positions = {}
    for i, name in enumerate(old_names):
        old_name_positions.setdefault(name, []).append(i)

    old_consumed = {name: 0 for name in old_name_positions}
    old_used = [False] * len(old_names)
    new_used = [False] * len(new_names)
    lines = []

    for j, name in enumerate(new_names):
        positions = old_name_positions.get(name, [])
        if old_consumed.get(name, 0) < len(positions):
            old_i = positions[old_consumed[name]]
            old_consumed[name] += 1
            old_used[old_i] = True
            new_used[j] = True
            if old_i != j:
                lines.append(f"{old_i + 1}. {name} -> {j + 1}")

    for j, name in enumerate(new_names):
        if not new_used[j]:
            lines.append(f"{j + 1}. {name} (новый)")

    for i, name in enumerate(old_names):
        if not old_used[i]:
            lines.append(f"{i + 1}. {name} (удален)")

    return "\n".join(lines) if lines else "Без изменений"
