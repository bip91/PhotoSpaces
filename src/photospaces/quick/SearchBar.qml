// Search and filters in one bar: the view chosen on the left is the first tag, every
// criterion a tag with its cross; typing suggests. One line always: the tags that do not
// fit, and what to do with the search, are behind « … » (page.search.moreMenu).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: bar
    property SuggestionList suggestions  // Set by Main: the list under the bar.
    property alias input: field
    readonly property bool listShown: page.suggestions.mode === "search"
    readonly property bool tagged: page.search.tags.length > 0
    readonly property int fontSize: page.display.fontSize
    readonly property int writing: fontSize * 5  // Room kept to type a word.
    readonly property int room: width - 12 - 18 - 10 - 6 - 6 * 3  // Without the loupe and the margins.
    // The tags first: the tools are written out where all of them fit, else in « … ».
    readonly property bool wide: room - tools.wanted - writing >= wantedByTags()
    readonly property int roomForTags: room - writing - (wide ? tools.wanted : more.width)
    property int made: 0  // The tags were drawn: counted again.

    function wantedByTags() {
        made
        let sum = 0
        for (let i = 0; i < tagRepeater.count; i++) if (tagRepeater.itemAt(i)) sum += tagRepeater.itemAt(i).wanted + 6
        return sum
    }
    // How many tags fit, the first always (cut if it must be).
    readonly property int fitting: {
        made
        let used = 0, n = 0
        for (; n < tagRepeater.count; n++) {
            const tag = tagRepeater.itemAt(n)
            if (!tag) break
            used += tag.wanted + 6
            if (n > 0 && used > roomForTags - (n < tagRepeater.count - 1 ? fontSize * 2.5 : 0)) break
        }
        return n
    }

    radius: 10 * theme.round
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
            id: tagRepeater
            model: page.search.tags
            onItemAdded: bar.made++
            delegate: AbstractButton {
                id: tag
                readonly property int wanted: Math.ceil(tagText.implicitWidth + cross.implicitWidth + 28)
                visible: index < bar.fitting
                Layout.preferredWidth: Math.min(wanted, Math.max(60, bar.roomForTags))
                implicitHeight: Math.max(28, tagText.implicitHeight + 8)
                hoverEnabled: true
                focusPolicy: Qt.NoFocus
                ToolTip.visible: hovered
                ToolTip.text: (tagText.truncated ? modelData.label + "\n" : "") + modelData.tooltip
                ToolTip.delay: 600
                background: Rectangle {
                    radius: 7 * theme.round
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
                        font.pixelSize: bar.fontSize - 2
                        font.weight: Font.Medium
                    }
                    Txt {
                        id: cross
                        Layout.rightMargin: 10
                        text: "×"
                        color: modelData.colour
                        font.pixelSize: bar.fontSize - 2
                        font.weight: Font.Medium
                    }
                }
                onClicked: page.search.removeTag(modelData.index)
            }
        }
        Btn {  // « +2 »: the tags that do not fit, said in the menu.
            id: others
            visible: bar.fitting < tagRepeater.count
            small: true
            quiet: true
            text: "+" + (tagRepeater.count - bar.fitting)
            tip: "Les autres critères"
            onClicked: moreMenu.show(page.search.moreMenu(bar.fitting), more.visible ? more : others, false)
        }
        TextField {
            id: field
            Layout.fillWidth: true
            leftPadding: 4
            font.family: theme.acts
            font.pixelSize: bar.fontSize - 1
            color: colours.text
            placeholderText: bar.tagged && !bar.wide ? "Ajouter…" : page.search.hint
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
        Row {  // What to do with the search, in words.
            id: tools
            readonly property int wanted: typeButton.implicitWidth
                + (count.text !== "" ? count.implicitWidth + 6 : 0)
                + (bar.tagged ? erase.implicitWidth + 6 + (page.search.canSave ? save.implicitWidth + 6 : 0) : 0)
            visible: bar.wide
            spacing: 6
            Txt {
                id: count
                anchors.verticalCenter: parent.verticalCenter
                visible: text !== ""
                text: page.search.count
                color: colours.muted
                font.pixelSize: bar.fontSize - 2
            }
            Btn {
                id: typeButton
                text: "Type"
                opens: true
                small: true
                quiet: true
                tip: "Ne montrer qu'un type de fichier"
                onClicked: typeMenu.show(page.search.typeMenu(), typeButton, false)
                MenuPopup { id: typeMenu; menuWidth: 260 }
            }
            Btn {
                id: save
                text: "Enregistrer"
                small: true
                quiet: true
                visible: bar.tagged && page.search.canSave
                tip: "Garder cette recherche dans les collections : une règle, qui se remplit toute seule"
                onClicked: page.search.save()
            }
            Btn {
                id: erase
                text: "Tout effacer"
                small: true
                quiet: true
                visible: bar.tagged
                onClicked: { field.text = ""; page.search.clear() }
            }
        }
        Btn {  // The same, where there is no room for them.
            id: more
            visible: !bar.wide && bar.tagged
            small: true
            quiet: true
            glyph: "dots"
            Accessible.name: "Que faire de cette recherche"
            tip: "Enregistrer cette recherche, tout effacer…"
            onClicked: moreMenu.show(page.search.moreMenu(bar.fitting), more, false)
        }
        MenuPopup { id: moreMenu; menuWidth: 300 }
    }
}
