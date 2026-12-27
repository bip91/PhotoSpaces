// « Retouche » (docs/maquette/VueEnGrand.html, screen 4): the sheet's other tab
// in the big view, on the current photo alone: framing, light and colours,
// effects (one setting each), size, the history of the session. Each
// gesture one undo step; a slider is one when let go. Python
// (quick/retouch.py) decides; this draws and passes on.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: panel
    clip: true
    contentWidth: availableWidth
    readonly property var r: page.retouch
    readonly property var v: r.values
    readonly property int inner: availableWidth - 36

    Column {
        x: 18
        width: panel.inner
        topPadding: 12
        bottomPadding: 18
        spacing: 8

        // What it reaches: this photo; the others checked, by a word.
        Rectangle {
            width: parent.width
            height: others.implicitHeight + 20
            radius: 8
            color: colours.background
            Txt {
                id: others
                x: 12; y: 10; width: parent.width - 24
                text: r.othersText
                wrapMode: Text.Wrap; elide: Text.ElideNone
                font.pixelSize: page.display.fontSize - 2
                color: text.endsWith("…") ? colours.accent : colours.text
                MouseArea { anchors.fill: parent; enabled: others.text.endsWith("…")
                            cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                            onClicked: r.applyToChecked() }
            }
        }

        Heading { text: "Cadrage" }
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: r.ratios
                Chip { text: modelData.label; on: v.ratio === modelData.key; onClicked: r.setRatio(modelData.key) }
            }
        }
        Flow {
            width: parent.width
            spacing: 6
            Btn { small: true; text: "↺ Tourner à gauche"; onClicked: r.turn(-1) }
            Btn { small: true; text: "↻ À droite"; onClicked: r.turn(1) }
            Btn { small: true; text: "⇋ Miroir"; primary: v.mirror; onClicked: r.mirror() }
        }
        // What was framed, taken away alone: the rest of the retouch kept.
        Flow {
            width: parent.width
            spacing: 6
            visible: v.cropped || v.degrees !== 0
            Btn { small: true; visible: v.cropped; text: "Retirer le recadrage"; onClicked: r.uncrop() }
            Btn { small: true; visible: v.degrees !== 0; text: "Retirer le redressement"; onClicked: r.unstraighten() }
        }

        Heading { text: "Lumière et couleurs" }
        // « Corriger automatiquement » (Picasa's « J'ai de la chance »): one click, then the sliders.
        Flow {
            width: parent.width
            spacing: 6
            Btn { small: true; primary: !v.balanced; text: v.balanced ? "✓ Corrigée automatiquement"
                                                                   : "Corriger automatiquement"
                  onClicked: r.auto() }
            Btn { small: true; visible: v.balanced; text: "Retirer"; onClicked: r.unbalance() }
        }
        Repeater {
            model: r.adjustments
            Setting {
                label: modelData.label
                from: -100; to: 100
                value: v[modelData.key]
                said: (value > 0 ? "+" : value < 0 ? "−" : "") + Math.abs(Math.round(value))
                onCommitted: (value) => r.adjust(modelData.key, Math.round(value))
            }
        }

        Heading { text: "Effets"; note: "un seul réglage chacun" }
        Grid {
            width: parent.width
            columns: 4
            spacing: 8
            Repeater {
                model: r.effects
                Column {
                    width: (panel.inner - 24) / 4
                    spacing: 4
                    readonly property bool on: modelData.key === v.effect
                    Rectangle {
                        width: parent.width; height: 54; radius: 8
                        color: colours.tile
                        Image {
                            anchors.fill: parent
                            source: modelData.image
                            sourceSize: Qt.size(160, 120)
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                        }
                        Rectangle { anchors.fill: parent; anchors.margins: -6; radius: 14; color: "transparent"
                                    border.width: 6; border.color: colours.panel }
                        Rectangle { anchors.fill: parent; radius: 8; color: "transparent"; visible: parent.parent.on
                                    border.width: 3; border.color: colours.accent }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                    onClicked: r.effect(modelData.key) }
                    }
                    Txt { width: parent.width; text: modelData.label; horizontalAlignment: Text.AlignHCenter
                          font.pixelSize: page.display.fontSize - 4
                          color: parent.on ? colours.accent_dark : colours.text
                          font.weight: parent.on ? Font.DemiBold : Font.Normal }
                }
            }
        }
        Setting {
            visible: v.effect !== ""
            label: v.effectLabel
            from: 0; to: 100
            value: v.amount
            said: Math.round(value) + " %"
            onCommitted: (value) => r.amount(Math.round(value))
        }

        Heading { text: "Taille" }
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: r.sizes
                Chip { text: modelData.label; on: v.size === modelData.side; onClicked: r.size(modelData.side) }
            }
        }

        Heading { text: "Historique" }
        Rectangle {
            width: parent.width
            height: steps.implicitHeight + 12
            radius: 10
            color: "transparent"
            border.color: colours.border
            Column {
                id: steps
                x: 6; y: 6
                width: parent.width - 12
                Repeater {
                    model: r.history
                    Rectangle {
                        width: steps.width; height: step.implicitHeight + 10; radius: 6
                        color: modelData.current ? colours.accent_light : (stepArea.containsMouse ? colours.background : "transparent")
                        Txt {
                            id: step
                            x: 8; anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 16
                            text: modelData.label
                            font.pixelSize: page.display.fontSize - 2
                            color: modelData.current ? colours.accent_dark : (modelData.undone ? colours.border_strong : colours.text)
                            font.weight: modelData.current ? Font.DemiBold : Font.Normal
                        }
                        MouseArea { id: stepArea; anchors.fill: parent; hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor; onClicked: r.goTo(index) }
                    }
                }
            }
        }
        Txt { width: parent.width; wrapMode: Text.Wrap; elide: Text.ElideNone; color: colours.muted
              font.pixelSize: page.display.fontSize - 3
              text: "L'original n'est jamais modifié. Un clic sur une étape y revient ; « Annuler » défait la dernière." }
    }

    // A section's title, in small capitals.
    component Heading: Row {
        property string text
        property string note: ""
        topPadding: 10
        spacing: 8
        Txt { text: parent.text.toUpperCase(); color: colours.muted; font.pixelSize: page.display.fontSize - 5
              font.weight: Font.Bold; font.letterSpacing: 1 }
        Txt { visible: parent.note !== ""; text: parent.note; color: colours.muted; font.pixelSize: page.display.fontSize - 4 }
    }

    // A choice among a few, on or off.
    component Chip: AbstractButton {
        id: chip
        property bool on: false
        implicitWidth: word.implicitWidth + 22; implicitHeight: 30
        focusPolicy: Qt.NoFocus
        hoverEnabled: true
        background: Rectangle { radius: 8; color: chip.on ? colours.accent_light : colours.panel
                                border.color: chip.on ? colours.accent : (chip.hovered ? colours.accent : colours.border_strong) }
        contentItem: Txt { id: word; text: chip.text; horizontalAlignment: Text.AlignHCenter
                           font.pixelSize: page.display.fontSize - 2
                           color: chip.on ? colours.accent_dark : colours.text
                           font.weight: chip.on ? Font.DemiBold : Font.Normal }
    }

    // A setting: its name, the slider, its value; one undo step when let go.
    component Setting: RowLayout {
        id: setting
        property string label
        property real from
        property real to
        property real value
        property string said
        signal committed(real value)
        width: panel.inner
        spacing: 10
        Txt { text: setting.label; Layout.preferredWidth: 92; font.pixelSize: page.display.fontSize - 2 }
        Slider {
            id: slider
            Layout.fillWidth: true
            from: setting.from; to: setting.to; stepSize: 1
            value: setting.value
            focusPolicy: Qt.NoFocus
            onMoved: setting.said = (setting.from < 0 ? ((value > 0 ? "+" : value < 0 ? "−" : "") + Math.abs(Math.round(value)))
                                                      : Math.round(value) + " %")
            onPressedChanged: if (!pressed && Math.round(value) !== Math.round(setting.value)) setting.committed(value)
            background: Rectangle {
                x: slider.leftPadding; y: slider.topPadding + slider.availableHeight / 2 - 2
                width: slider.availableWidth; height: 4; radius: 2; color: colours.border
            }
            handle: Rectangle {
                x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                y: slider.topPadding + slider.availableHeight / 2 - 9
                width: 18; height: 18; radius: 9
                color: slider.pressed ? colours.accent_light : colours.panel
                border.color: colours.accent; border.width: 2
            }
        }
        Txt { text: setting.said; Layout.preferredWidth: 40; horizontalAlignment: Text.AlignRight
              color: colours.muted; font.pixelSize: page.display.fontSize - 3 }
    }
}
