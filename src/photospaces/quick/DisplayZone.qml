// « Affichage »: the size of the text, the size of the photos, how they are
// grouped, and the kind of display (shown only when there is more than one:
// core/displays).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    spacing: 6

    Btn { text: "A−"; quiet: true; tip: "Texte plus petit"; onClicked: page.display.changeFontSize(-1) }
    Btn { text: "A+"; quiet: true; tip: "Texte plus grand"; onClicked: page.display.changeFontSize(1) }

    Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 24; color: colours.border
                Layout.leftMargin: 6; Layout.rightMargin: 6 }

    // The photos' size: a small photo, the slider, a big photo.
    Rectangle {
        width: 12; height: 10; radius: 2
        color: "transparent"; border.color: colours.muted; border.width: 1.5
        MouseArea { anchors.fill: parent; anchors.margins: -8; cursorShape: Qt.PointingHandCursor
                    onClicked: page.display.stepPhotoSize(-1) }
    }
    Slider {
        id: size
        Layout.preferredWidth: 120
        from: page.display.photoSizeMin; to: page.display.photoSizeMax; stepSize: 20
        snapMode: Slider.SnapAlways
        value: page.display.photoSize
        focusPolicy: Qt.NoFocus
        onMoved: page.display.setPhotoSize(value)
        hoverEnabled: true
        ToolTip.visible: hovered || pressed
        ToolTip.text: "Taille des photos (Ctrl + molette)"
        ToolTip.delay: 600
        background: Rectangle {
            x: size.leftPadding
            y: size.topPadding + size.availableHeight / 2 - height / 2
            width: size.availableWidth; height: 4; radius: 2
            color: colours.border
            Rectangle { width: size.visualPosition * parent.width; height: parent.height
                        radius: 2; color: colours.accent }
        }
        handle: Rectangle {
            x: size.leftPadding + size.visualPosition * (size.availableWidth - width)
            y: size.topPadding + size.availableHeight / 2 - height / 2
            width: 18; height: 18; radius: 9
            color: size.pressed ? colours.accent_light : colours.panel
            border.color: colours.accent; border.width: 2
        }
    }
    Rectangle {
        width: 20; height: 16; radius: 3
        color: "transparent"; border.color: colours.muted; border.width: 1.5
        MouseArea { anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor
                    onClicked: page.display.stepPhotoSize(1) }
    }

    // How the photos are grouped: by day, month, year (core/attributes.groupings).
    Btn {
        id: groupButton
        Layout.leftMargin: 8
        small: true
        quiet: true
        text: page.display.grouping + " ▾"
        tip: "Regrouper les photos par jour, par mois ou par année"
        onClicked: groupMenu.show(page.display.groupingMenu(), groupButton, false)
        MenuPopup { id: groupMenu; menuWidth: 220 }
    }

    // The page's displays: « Grille | En grand | Carte », the same view.
    Rectangle {
        visible: page.display.kinds.length > 1
        Layout.leftMargin: 8
        implicitWidth: kindRow.width + 2; implicitHeight: 34
        radius: 8; color: "transparent"; border.color: colours.border
        clip: true
        Row {
            id: kindRow
            x: 1; y: 1
            Repeater {
                model: page.display.kinds
                delegate: AbstractButton {
                    readonly property bool chosen: modelData.key === page.display.kind
                    width: label.implicitWidth + 24; height: 32
                    focusPolicy: Qt.NoFocus
                    hoverEnabled: true
                    background: Rectangle { color: chosen ? colours.accent : (parent.hovered ? colours.accent_light : "transparent") }
                    contentItem: Txt {
                        id: label
                        text: modelData.label
                        horizontalAlignment: Text.AlignHCenter
                        color: chosen ? "white" : colours.text
                        font.weight: chosen ? Font.Bold : Font.Normal
                    }
                    onClicked: page.display.setKind(modelData.key)
                }
            }
        }
    }
}
