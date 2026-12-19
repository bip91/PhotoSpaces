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
    // Short of room, the tags go on more lines and the bar grows: the
    // buttons on the right stay whole, and so do the tags.
    implicitHeight: Math.max(44, tags.implicitHeight + 8)

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 12; anchors.rightMargin: 6
        spacing: 6
        Loupe { Layout.rightMargin: 4; Layout.alignment: Qt.AlignTop; Layout.topMargin: 10 }
        Flow {
            id: tags
            Layout.fillWidth: true
            Layout.topMargin: 4; Layout.bottomMargin: 4
            spacing: 6
            // Where the last tag ends on its line, for the field after it.
            property real lastRight: {
                const n = tagRepeater.count
                const last = n > 0 ? tagRepeater.itemAt(n - 1) : null
                return last ? last.x + last.width : 0
            }
            Repeater {
                id: tagRepeater
                model: page.search.tags
                delegate: Item {  // A line's height, the tag centred in it.
                    width: tag.width
                    height: field.implicitHeight
                    AbstractButton {
                    id: tag
                    anchors.verticalCenter: parent.verticalCenter
                    height: 30
                    width: Math.min(tagText.implicitWidth + cross.implicitWidth + 28, tags.width)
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
                    contentItem: RowLayout {
                        spacing: 6
                        Txt {
                            id: tagText
                            Layout.fillWidth: true
                            Layout.leftMargin: 10
                            text: modelData.label
                            color: modelData.colour
                            font.pixelSize: page.display.fontSize - 2
                            font.weight: Font.Medium
                        }
                        Txt {
                            id: cross
                            Layout.rightMargin: 10
                            text: "×"
                            color: modelData.colour
                            font.pixelSize: page.display.fontSize - 2
                            font.weight: Font.Medium
                        }
                    }
                    onClicked: page.search.removeTag(modelData.index)
                    }
                }
            }
            TextField {
                id: field
                // The rest of the line, the buttons after it; when that leaves
                // too little, the buttons go to the next line, then the field.
                width: {
                    const room = tags.width - tags.lastRight - (tags.lastRight > 0 ? tags.spacing : 0)
                    const withTools = room - tools.width - tags.spacing
                    if (withTools >= 160) return withTools
                    return room >= 160 ? room : tags.width
                }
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
            Row {  // The bar's own buttons, at the end of the last line.
                id: tools
                spacing: 6
                height: field.implicitHeight
                Btn {
                    anchors.verticalCenter: parent.verticalCenter
                    id: typeButton
                    text: "Type ▾"
                    small: true
                    quiet: true
                    tip: "Ne montrer qu'un type de fichier"
                    onClicked: typeMenu.show(page.search.typeMenu(), typeButton, false)
                    MenuPopup { id: typeMenu; menuWidth: 260 }
                }
                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    text: page.search.count
                    visible: text !== ""
                    color: colours.muted
                    font.pixelSize: page.display.fontSize - 2
                }
                Btn {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Enregistrer"
                    small: true
                    visible: page.search.canSave
                    tip: "Garder cette recherche dans les collections : une règle, qui se remplit toute seule"
                    onClicked: page.search.save()
                }
                Btn {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Tout effacer"
                    small: true
                    quiet: true
                    enabled: page.search.canClear || field.text !== ""
                    onClicked: { field.text = ""; page.search.clear() }
                }
            }
        }
    }
}
