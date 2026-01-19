# Anki Duplicates Remover
# Copyright (C) 2026  StayBlue
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

from anki.models import NotetypeId
from anki.notes import NoteId
from aqt import mw
from aqt.operations.note import remove_notes
from aqt.qt import (
    QAction,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from aqt.utils import tooltip


class DeckSelectionDialog(QDialog):
    deck1_combo: QComboBox
    deck2_combo: QComboBox
    next_button: QPushButton
    cancel_button: QPushButton

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Find Duplicates - Select Decks")
        self.setMinimumWidth(400)

        layout = QVBoxLayout()

        # Deck 1 selection
        layout.addWidget(QLabel("Deck 1:"))
        self.deck1_combo = QComboBox()
        layout.addWidget(self.deck1_combo)

        # Deck 2 selection
        layout.addWidget(QLabel("Deck 2:"))
        self.deck2_combo = QComboBox()
        layout.addWidget(self.deck2_combo)

        # Populate deck combos
        if mw.col is not None:
            decks = mw.col.decks.all_names_and_ids(skip_empty_default=True)
            for deck in decks:
                self.deck1_combo.addItem(deck.name, deck.id)
                self.deck2_combo.addItem(deck.name, deck.id)

        # Buttons
        button_layout = QHBoxLayout()
        self.next_button = QPushButton("Next")
        self.cancel_button = QPushButton("Cancel")
        button_layout.addWidget(self.next_button)
        button_layout.addWidget(self.cancel_button)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        _ = self.next_button.clicked.connect(self.accept)
        _ = self.cancel_button.clicked.connect(self.reject)

    def get_selected_decks(self) -> tuple[str, str]:
        deck1_name = self.deck1_combo.currentText()
        deck2_name = self.deck2_combo.currentText()
        return deck1_name, deck2_name


class FieldMappingDialog(QDialog):
    deck1_name: str
    deck2_name: str
    field1_combo: QComboBox
    field2_combo: QComboBox
    find_button: QPushButton
    back_button: QPushButton

    def __init__(self, deck1_name: str, deck2_name: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Find Duplicates - Map Fields")
        self.setMinimumWidth(400)
        self.deck1_name = deck1_name
        self.deck2_name = deck2_name

        layout = QVBoxLayout()

        # Field 1 selection
        layout.addWidget(QLabel(f"Field from '{deck1_name}':"))
        self.field1_combo = QComboBox()
        layout.addWidget(self.field1_combo)

        # Field 2 selection
        layout.addWidget(QLabel(f"Field from '{deck2_name}':"))
        self.field2_combo = QComboBox()
        layout.addWidget(self.field2_combo)

        # Populate field combos
        fields1 = self._get_fields_for_deck(deck1_name)
        fields2 = self._get_fields_for_deck(deck2_name)

        for field in fields1:
            self.field1_combo.addItem(field)
        for field in fields2:
            self.field2_combo.addItem(field)

        # Buttons
        button_layout = QHBoxLayout()
        self.find_button = QPushButton("Find Duplicates")
        self.back_button = QPushButton("Back")
        button_layout.addWidget(self.find_button)
        button_layout.addWidget(self.back_button)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        _ = self.find_button.clicked.connect(self.accept)
        _ = self.back_button.clicked.connect(self.reject)

    def _get_fields_for_deck(self, deck_name: str) -> list[str]:
        if mw.col is None:
            return []
        note_ids = mw.col.find_notes(f'deck:"{deck_name}"')
        notetype_ids: set[NotetypeId] = set()

        for note_id in note_ids:
            note = mw.col.get_note(note_id)
            notetype_ids.add(NotetypeId(note.mid))

        fields: set[str] = set()
        for notetype_id in notetype_ids:
            notetype = mw.col.models.get(notetype_id)
            if notetype:
                for field_name in mw.col.models.field_names(notetype):
                    fields.add(field_name)

        return sorted(fields)

    def get_selected_fields(self) -> tuple[str, str]:
        field1 = self.field1_combo.currentText()
        field2 = self.field2_combo.currentText()
        return field1, field2


class ResultsDialog(QDialog):
    duplicates: list[tuple[str, list[int], list[int]]]
    deck1_name: str
    deck2_name: str
    results_list: QListWidget
    remove_button: QPushButton
    close_button: QPushButton

    def __init__(
        self,
        duplicates: list[tuple[str, list[int], list[int]]],
        deck1_name: str,
        deck2_name: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Find Duplicates - Results")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)

        self.duplicates = duplicates
        self.deck1_name = deck1_name
        self.deck2_name = deck2_name

        layout = QVBoxLayout()

        # Summary
        summary = QLabel(
            f"Found {len(duplicates)} duplicate(s) between '{deck1_name}' and '{deck2_name}'"
        )
        layout.addWidget(summary)

        # Results list
        self.results_list = QListWidget()
        for value, note_ids_1, note_ids_2 in duplicates:
            display_value = value[:50] + "..." if len(value) > 50 else value
            self.results_list.addItem(
                f'"{display_value}" - {len(note_ids_1)} in {deck1_name}, {len(note_ids_2)} in {deck2_name}'
            )
        layout.addWidget(self.results_list)

        # Buttons
        button_layout = QHBoxLayout()
        self.remove_button = QPushButton("Remove Duplicates")
        self.close_button = QPushButton("Close")
        button_layout.addWidget(self.remove_button)
        button_layout.addWidget(self.close_button)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        _ = self.remove_button.clicked.connect(self._on_remove_clicked)
        _ = self.close_button.clicked.connect(self.accept)

        # Disable remove button if no duplicates
        if not duplicates:
            self.remove_button.setEnabled(False)

    def _on_remove_clicked(self) -> None:
        notes_to_remove = determine_notes_to_remove(self.duplicates)

        if not notes_to_remove:
            tooltip("No notes to remove")
            return

        reply = QMessageBox.question(
            self,
            "Confirm Removal",
            f"Delete {len(notes_to_remove)} note(s) with lower review intervals?\n\nThis action can be undone with Edit → Undo.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            note_ids = [NoteId(nid) for nid in notes_to_remove]
            remove_notes(parent=self, note_ids=note_ids).success(
                lambda _: tooltip(f"Deleted {len(note_ids)} note(s)")
            ).run_in_background()
            self.accept()


def get_average_interval(note_id: int) -> float:
    if mw.col is None:
        return 0.0
    card_ids = mw.col.card_ids_of_note(NoteId(note_id))
    if not card_ids:
        return 0.0
    total_interval = sum(mw.col.get_card(cid).ivl for cid in card_ids)
    return total_interval / len(card_ids)


def determine_notes_to_remove(
    duplicates: list[tuple[str, list[int], list[int]]],
) -> list[int]:
    notes_to_remove: list[int] = []

    for _value, note_ids_1, note_ids_2 in duplicates:
        # Calculate average interval for all notes in each deck
        avg_1 = (
            sum(get_average_interval(nid) for nid in note_ids_1) / len(note_ids_1)
            if note_ids_1
            else 0.0
        )
        avg_2 = (
            sum(get_average_interval(nid) for nid in note_ids_2) / len(note_ids_2)
            if note_ids_2
            else 0.0
        )

        # Remove notes from deck with lower average interval
        if avg_1 >= avg_2:
            notes_to_remove.extend(note_ids_2)
        else:
            notes_to_remove.extend(note_ids_1)

    return notes_to_remove


def find_duplicates(
    deck1_name: str, deck2_name: str, field1: str, field2: str
) -> list[tuple[str, list[int], list[int]]]:
    if mw.col is None:
        return []
    notes_1 = mw.col.find_notes(f'deck:"{deck1_name}"')
    notes_2 = mw.col.find_notes(f'deck:"{deck2_name}"')

    values_1: dict[str, list[int]] = {}
    for note_id in notes_1:
        note = mw.col.get_note(note_id)
        if field1 in note:
            val = note[field1].strip().lower()
            values_1.setdefault(val, []).append(note_id)

    values_2: dict[str, list[int]] = {}
    for note_id in notes_2:
        note = mw.col.get_note(note_id)
        if field2 in note:
            val = note[field2].strip().lower()
            values_2.setdefault(val, []).append(note_id)

    duplicates: list[tuple[str, list[int], list[int]]] = []
    for val in values_1:
        if val and val in values_2:
            duplicates.append((val, values_1[val], values_2[val]))

    return duplicates


def show_find_duplicates() -> None:
    # Step 1: Select decks
    deck_dialog = DeckSelectionDialog(mw)
    if deck_dialog.exec() != QDialog.DialogCode.Accepted:
        return

    deck1_name, deck2_name = deck_dialog.get_selected_decks()

    # Step 2: Map fields
    field_dialog = FieldMappingDialog(deck1_name, deck2_name, mw)
    if field_dialog.exec() != QDialog.DialogCode.Accepted:
        return

    field1, field2 = field_dialog.get_selected_fields()

    # Step 3: Find and show duplicates
    duplicates = find_duplicates(deck1_name, deck2_name, field1, field2)
    results_dialog = ResultsDialog(duplicates, deck1_name, deck2_name, mw)
    _ = results_dialog.exec()


action = QAction("Find Duplicates", mw)
_ = action.triggered.connect(show_find_duplicates)
_ = mw.form.menuTools.addAction(action)
