// Search and filters in one bar: the view chosen on the left is the first
// tag, every criterion a tag with its cross; typing suggests.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: bar
    property SuggestionList suggestions  // Set by Main: the list under the bar.
    property alias input: field
    readonly property bool listShown: page.suggestions.mode === "search"

    radius: 10
    color: colours.panel
    border.width: field.activeFocus ? 2 : 1
    border.color: field.activeFocus ? colours.accent : colours.border_strong
    implicitHeight: Math.max(44, field.implicitHeight + 8)

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 12; anchors.rightMargin: 6
        spacing: 6
        Loupe { Layout.rightMargin: 4 }
        Repeater {
            model: page.search.tags
            delegate: AbstractButton {
                id: tag
                implicitHeight: 30
                implicitWidth: Math.min(tagText.implicitWidth + 24, 260)
                hoverEnabled: true
                focusPolicy: Qt.NoFocus
                ToolTip.visible: hovered
                ToolTip.text: modelData.tooltip
                ToolTip.delay: 600
                background: Rectangle {
                    radius: 15
                    color: modelData.background
                    border.width: tag.hovered ? 1 : 0
                    border.color: modelData.colour
                }
                contentItem: Txt {
                    id: tagText
                    text: modelData.label + "  ×"
                    color: modelData.colour
                    font.pixelSize: page.display.fontSize - 2
                    font.weight: Font.Medium
                    horizontalAlignment: Text.AlignHCenter
                }
                onClicked: page.search.removeTag(modelData.index)
            }
        }
        TextField {
            id: field
            Layout.fillWidth: true
            Layout.minimumWidth: 200  // Tags never squeeze the typing space away.
            font.family: "Inter"
            font.pixelSize: page.display.fontSize - 1
            color: colours.text
            placeholderText: page.search.hint
            placeholderTextColor: colours.muted
            selectByMouse: true
            background: null
            Accessible.name: "Rechercher ou filtrer"
            onTextEdited: page.search.typed(text, false)
            onPressed: if (!bar.listShown) page.search.typed(text, true)
            onActiveFocusChanged: if (!activeFocus && bar.listShown) page.suggestions.hide()
            Keys.onPressed: (event) => {
                const shown = bar.listShown
                if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) {
                    if (shown) bar.suggestions.move(event.key === Qt.Key_Down ? 1 : -1)
                    else page.search.typed(text, true)
                    event.accepted = true
                } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                    text = shown && bar.suggestions.currentIndex >= 0
                        ? page.suggestions.choose(bar.suggestions.currentIndex) : page.search.enter(text)
                    event.accepted = true
                } else if (event.key === Qt.Key_Escape) {
                    if (shown) page.suggestions.hide(); else text = ""
                    event.accepted = true
                } else if (event.key === Qt.Key_Backspace && text === "") {
                    page.search.removeLastTag()
                    event.accepted = true
                }
            }
        }
        Btn {
            id: typeButton
            text: "Type ▾"
            small: true
            quiet: true
            tip: "Ne montrer qu'un type de fichier"
            onClicked: typeMenu.show(page.search.typeMenu(), typeButton, false)
            MenuPopup { id: typeMenu; menuWidth: 260 }
        }
        Txt {
            text: page.search.count
            visible: text !== ""
            color: colours.muted
            font.pixelSize: page.display.fontSize - 2
        }
        Btn {
            text: "Enregistrer"
            small: true
            visible: page.search.canSave
            tip: "Garder cette recherche dans les collections : une règle, qui se remplit toute seule"
            onClicked: page.search.save()
        }
        Btn {
            text: "Tout effacer"
            small: true
            quiet: true
            enabled: page.search.canClear || field.text !== ""
            onClicked: { field.text = ""; page.search.clear() }
        }
    }
}
