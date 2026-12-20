// A switch between states, side by side (« Grille | En grand | Carte », « 1 | 2 | 4 »,
// « Fiche | Retouche »): the same look everywhere, light; solid blue is for actions.
// choices: [{key, label, tip}]; current: the lit key ("" for none); picked(key) on a click.
import QtQuick
import QtQuick.Controls

Rectangle {
    id: seg
    property var choices: []
    property string current: ""
    property int itemWidth: 0  // 0: each as wide as its word.
    signal picked(string key)

    implicitWidth: row.width + 2
    implicitHeight: 34
    radius: 8
    color: colours.panel
    border.color: colours.border_strong
    clip: true

    Row {
        id: row
        x: 1; y: 1
        Repeater {
            model: seg.choices
            AbstractButton {
                id: choice
                readonly property bool lit: modelData.key === seg.current
                readonly property bool allowed: modelData.enabled !== false  // Else greyed, its reason on hover.
                width: seg.itemWidth > 0 ? seg.itemWidth : word.implicitWidth + 26
                height: 32
                focusPolicy: Qt.NoFocus
                hoverEnabled: true
                ToolTip.visible: hovered && !!modelData.tip
                ToolTip.text: modelData.tip || ""
                ToolTip.delay: 600
                background: Rectangle {
                    color: choice.lit ? colours.accent_light : (choice.hovered && choice.allowed ? "#F0EEE9" : "transparent")
                    Rectangle {  // A thin rule between two choices.
                        visible: index > 0
                        width: 1; height: parent.height
                        color: colours.border
                    }
                }
                contentItem: Txt {
                    id: word
                    text: modelData.label
                    horizontalAlignment: Text.AlignHCenter
                    color: choice.lit ? colours.accent_dark : (choice.allowed ? colours.text : colours.muted)
                    opacity: choice.allowed ? 1 : 0.6
                    font.weight: choice.lit ? Font.DemiBold : Font.Normal
                }
                onClicked: if (allowed) seg.picked(modelData.key)
            }
        }
    }
}
