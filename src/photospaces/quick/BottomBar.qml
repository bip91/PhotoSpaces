// The bar across the bottom: the checks and their tools on the left; on the
// right « Que faire ? » and « Répéter », then the verbs (an icon, a word);
// the trash always on the right.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: bar
    property SuggestionList suggestions
    property alias actionInput: what
    readonly property bool listShown: page.suggestionsFor === "action"
    readonly property bool some: page.checkedCount > 0

    color: colours.panel
    implicitHeight: content.implicitHeight + 22
    Rectangle { width: parent.width; height: 1; color: colours.border }

    RowLayout {
        id: content
        anchors.fill: parent
        anchors.leftMargin: 20; anchors.rightMargin: 20
        anchors.topMargin: 12; anchors.bottomMargin: 10
        spacing: 18

        ColumnLayout {
            Layout.minimumWidth: 230
            Layout.fillWidth: false  // A layout in a layout stretches by default.
            Layout.alignment: Qt.AlignTop
            spacing: 2
            Txt { text: page.checkedText; font.pixelSize: page.fontSize; font.weight: Font.Bold
                  Layout.fillWidth: true }
            RowLayout {
                visible: page.outsideText !== ""
                spacing: 8
                Txt { text: page.outsideText; color: colours.warning_text; font.pixelSize: page.fontSize - 2 }
                Txt {
                    visible: !page.trashMode
                    text: "les voir"
                    color: colours.accent
                    font.underline: true
                    font.pixelSize: page.fontSize - 2
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: page.showChecked() }
                }
            }
            // The tools of the checks; in the trash, putting everything back.
            RowLayout {
                spacing: 2
                ActionTool { verb: actions.item("check_all") }
                ActionTool { verb: actions.item("invert") }
                ActionTool { verb: actions.item("clear") }
                ActionTool { verb: actions.item("restore") }
            }
        }
        Rectangle { Layout.fillHeight: true; Layout.preferredWidth: 1; color: colours.border }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            RowLayout {
                spacing: 8
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(38, what.implicitHeight + 6)
                    radius: 10
                    color: colours.background
                    border.width: what.activeFocus ? 2 : 1
                    border.color: what.activeFocus ? colours.accent : colours.border
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12; anchors.rightMargin: 10
                        Txt { text: "›"; color: colours.accent; font.pixelSize: 20; font.weight: Font.Bold }
                        TextField {
                            id: what
                            Layout.fillWidth: true
                            font.family: "Inter"; font.pixelSize: page.fontSize - 1
                            color: colours.text
                            placeholderText: "Que faire ? Tapez : album, corbeille, grand…"
                            placeholderTextColor: colours.muted
                            selectByMouse: true
                            background: null
                            Accessible.name: "Que faire ?"
                            onTextEdited: page.actionTyped(text, false)
                            onPressed: if (!bar.listShown) page.actionTyped(text, true)
                            onActiveFocusChanged: if (!activeFocus && bar.listShown) page.hideSuggestions()
                            Keys.onPressed: (event) => {
                                if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) {
                                    if (bar.listShown) bar.suggestions.move(event.key === Qt.Key_Down ? 1 : -1)
                                    else page.actionTyped(text, true)
                                    event.accepted = true
                                } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                                    if (bar.listShown && bar.suggestions.currentIndex >= 0)
                                        text = page.chooseSuggestion(bar.suggestions.currentIndex)
                                    event.accepted = true
                                } else if (event.key === Qt.Key_Escape) {
                                    if (bar.listShown) page.hideSuggestions(); else text = ""
                                    event.accepted = true
                                }
                            }
                        }
                        Txt { text: "Ctrl K"; color: colours.muted; font.pixelSize: 12 }
                    }
                }
                // « Répéter : <the last action> », on the photos checked now;
                // its arrow lists the other recent ones.
                Row {
                    Layout.maximumWidth: 360
                    Btn {
                        id: repeatButton
                        width: Math.min(implicitWidth, 320)
                        implicitHeight: 38
                        text: page.repeatText
                        enabled: page.canRepeat
                        tip: page.repeatTooltip
                        onClicked: page.repeat()
                    }
                    Btn {
                        id: repeatArrow
                        implicitHeight: 38
                        implicitWidth: 30
                        text: "▾"
                        tip: "Les autres actions récentes"
                        onClicked: repeatMenu.show(page.repeatMenu(), repeatArrow, true)
                        MenuPopup { id: repeatMenu }
                    }
                }
            }
            RowLayout {
                spacing: 2
                ActionTool { verb: actions.item("large") }
                ActionTool { verb: actions.item(page.allFavorite ? "unfavorite" : "favorite") }
                Tool {
                    id: albumTool
                    visible: !page.trashMode; enabled: bar.some
                    text: "Album ▾"; glyph: "album"
                    tip: "Ajouter les photos cochées à un album, ou en créer un"
                    onClicked: albumMenu.show(page.albumMenu(), albumTool, true)
                    MenuPopup { id: albumMenu }
                }
                ActionTool { verb: actions.item("album_remove") }
                Tool {
                    id: moreTool
                    text: "Autres ▾"; glyph: "dots"; tip: "Toutes les actions, par thème"
                    onClicked: moreMenu.show(page.allActionsMenu(), moreTool, true)
                    MenuPopup { id: moreMenu; menuWidth: 400 }
                }
                Item { Layout.fillWidth: true }
                ActionTool { verb: actions.item("trash"); tint: colours.trash_dark }
                ActionTool { verb: actions.item("empty_trash"); tint: colours.trash_dark }
            }
        }
    }
}
