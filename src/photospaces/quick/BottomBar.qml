// The bar across the bottom (docs/06): what is checked on the left; on the
// right « Que faire ? » and « Répéter », then the verbs, always in the same
// order (quick/bar.py: each opens a menu headed by what it acts on); the
// trash always on the right. Its height never changes.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: bar
    property SuggestionList suggestions
    property alias actionInput: what
    property var verbs: ({})  // Their buttons, by key (the first gestures show one).
    readonly property bool alone: page.aside  // No photo to act on: only the line to type in.
    readonly property bool listShown: page.suggestions.mode === "action"

    color: "transparent"
    implicitHeight: content.implicitHeight + 22

    RowLayout {
        id: content
        anchors.fill: parent
        anchors.leftMargin: 20; anchors.rightMargin: 20
        anchors.topMargin: 12; anchors.bottomMargin: 10
        spacing: 18

        ColumnLayout {
            visible: !bar.alone
            Layout.minimumWidth: 230
            Layout.fillWidth: false  // A layout in a layout stretches by default.
            Layout.fillHeight: true
            spacing: 2
            Txt { text: page.checks.text; font.pixelSize: page.display.fontSize; font.weight: Font.Bold
                  Layout.fillWidth: true }
            RowLayout {
                visible: page.checks.outsideText !== ""
                spacing: 8
                Txt { text: page.checks.outsideText; color: colours.warning_text; font.pixelSize: page.display.fontSize - 2 }
                Txt {
                    visible: page.actions.item("show_checked").shown
                    text: "les voir"
                    color: colours.accent
                    font.underline: true
                    font.pixelSize: page.display.fontSize - 2
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: page.showChecked() }
                }
            }
            Item { Layout.fillHeight: true }
            RowLayout {  // On the line of the verbs, drawn as they are.
                spacing: 2
                Layout.leftMargin: -8
                ActionTool { verb: page.actions.item("check_all"); tint: colours.accent_dark }
                ActionTool {  // Its place kept while nothing is checked: the verbs do not move.
                    readonly property bool useful: page.checks.count > 0
                    verb: page.actions.item("clear")
                    tint: colours.accent_dark
                    opacity: useful ? 1 : 0
                    enabled: useful
                }
            }
        }
        Rectangle { visible: !bar.alone; Layout.fillHeight: true; Layout.preferredWidth: 1; color: colours.border_strong; opacity: 0.6 }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            RowLayout {
                spacing: 8
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(38, what.implicitHeight + 6)
                    radius: 10 * theme.round
                    color: colours.panel
                    border.width: what.activeFocus ? 2 : 1
                    border.color: what.activeFocus ? colours.accent : colours.border_strong
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12; anchors.rightMargin: 10
                        Chevron { way: "right"; ink: colours.accent; width: 16; height: 16; sourceSize: Qt.size(16, 16) }
                        TextField {
                            id: what
                            Layout.fillWidth: true
                            font.family: theme.acts; font.pixelSize: page.display.fontSize - 1
                            color: colours.text
                            placeholderText: bar.alone ? "Que faire ? Tapez : courriel, Nextcloud, taille du texte…"
                                                       : "Que faire ? Tapez : album, corbeille, montrer 2024…"
                            placeholderTextColor: colours.muted
                            selectByMouse: true
                            background: null
                            Accessible.name: "Que faire ?"
                            onTextEdited: page.actions.typed(text, false)
                            onPressed: if (!bar.listShown) page.actions.typed(text, true)
                            onActiveFocusChanged: if (!activeFocus && bar.listShown) page.suggestions.hide()
                            Keys.onPressed: (event) => {
                                if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) {
                                    if (bar.listShown) bar.suggestions.move(event.key === Qt.Key_Down ? 1 : -1)
                                    else page.actions.typed(text, true)
                                    event.accepted = true
                                } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                                    if (bar.listShown && bar.suggestions.currentIndex >= 0)
                                        text = page.suggestions.choose(bar.suggestions.currentIndex)
                                    event.accepted = true
                                } else if (event.key === Qt.Key_Escape) {
                                    if (bar.listShown) page.suggestions.hide(); else text = ""
                                    event.accepted = true
                                }
                            }
                        }
                        Txt { text: "Ctrl K"; color: colours.muted; font.pixelSize: 12 }
                    }
                }
                // « Répéter : <the last action> », on the photos checked now;
                // its arrow lists the other recent ones.
                Rectangle {  // One piece: the action, then the others behind its arrow.
                    visible: !bar.alone
                    Layout.maximumWidth: 360
                    implicitWidth: repeatRow.width; implicitHeight: repeatRow.height
                    radius: 8 * theme.round
                    color: colours.panel
                    border.color: colours.border_strong
                    Rectangle {
                        visible: theme.labelled
                        anchors.fill: parent; anchors.margins: 2
                        color: "transparent"; border.color: colours.border_strong; opacity: 0.5
                    }
                    Rectangle { x: repeatArrow.x; y: 8; width: 1; height: parent.height - 16; color: colours.border_strong }
                    Row {
                    id: repeatRow
                    Btn {
                        id: repeatButton
                        bare: true
                        width: Math.min(implicitWidth, 320)
                        implicitHeight: 38
                        text: page.actions.repeatText
                        enabled: page.actions.canRepeat
                        tip: page.actions.repeatTip
                        onClicked: page.actions.repeat()
                    }
                    Btn {
                        id: repeatArrow
                        bare: true
                        implicitHeight: 38
                        implicitWidth: 30
                        opens: true
                        tip: "Les autres actions récentes"
                        onClicked: repeatMenu.show(page.actions.repeatMenu(), repeatArrow, true)
                        MenuPopup { id: repeatMenu }
                    }
                    }
                }
            }
            RowLayout {  // Its height kept: the bar never moves.
                opacity: bar.alone ? 0 : 1
                enabled: !bar.alone
                spacing: 2
                Repeater {
                    model: page.bar.verbs
                    Tool {
                        id: verbTool
                        required property var modelData
                        visible: modelData.shown
                        implicitWidth: Math.max(104, contentItem.implicitWidth + 20)
                        text: modelData.word; opens: true; glyph: modelData.icon
                        down: verbMenu.opened
                        Component.onCompleted: { const all = Object.assign({}, bar.verbs); all[modelData.key] = verbTool; bar.verbs = all }
                        onClicked: verbMenu.show(modelData.menu(), verbTool, true)
                        MenuPopup { id: verbMenu; menuWidth: 340 }
                    }
                }
                ActionTool { verb: page.actions.item("restore_all") }
                Txt {
                    visible: text !== ""
                    text: page.bar.hint
                    color: colours.muted
                    font.pixelSize: page.display.fontSize - 2
                    wrapMode: Text.WordWrap
                    Layout.leftMargin: 14
                    Layout.maximumWidth: page.display.fontSize * 28
                    Layout.preferredHeight: hintHeight.implicitHeight
                    verticalAlignment: Text.AlignVCenter
                    Tool { id: hintHeight; visible: false; text: " " }  // As high as the verbs: the bar does not move.
                }
                Item { Layout.fillWidth: true }
                ActionTool { verb: page.actions.item("trash"); tint: colours.trash_dark; visible: page.bar.some && verb.shown }
                ActionTool { verb: page.actions.item("empty_trash"); tint: colours.trash_dark }
            }
        }
    }
}
