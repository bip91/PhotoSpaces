// « Affichage »: the size of the text, the size of the photos, and the kind
// of display (shown only when there is more than one: core/displays).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    spacing: 6

    Btn { text: "A−"; quiet: true; tip: "Texte plus petit"; onClicked: page.changeFontSize(-1) }
    Btn { text: "A+"; quiet: true; tip: "Texte plus grand"; onClicked: page.changeFontSize(1) }

    Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 24; color: colours.border
                Layout.leftMargin: 6; Layout.rightMargin: 6 }

    // The photos' size: a small photo, the slider, a big photo.
    Rectangle {
        width: 12; height: 10; radius: 2
        color: "transparent"; border.color: colours.muted; border.width: 1.5
        MouseArea { anchors.fill: parent; anchors.margins: -8; cursorShape: Qt.PointingHandCursor
                    onClicked: page.stepPhotoSize(-1) }
    }
    Slider {
        id: size
        Layout.preferredWidth: 120
        from: page.photoSizeMin; to: page.photoSizeMax; stepSize: 20
        snapMode: Slider.SnapAlways
        value: page.photoSize
        focusPolicy: Qt.NoFocus
        onMoved: page.setPhotoSize(value)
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
                    onClicked: page.stepPhotoSize(1) }
    }

    // The kind of display: grid, band, list… when there is a choice.
    Row {
        visible: page.displays.length > 1
        Layout.leftMargin: 8
        spacing: 0
        Repeater {
            model: page.displays
            delegate: Btn {
                small: true
                text: modelData.label
                primary: modelData.key === page.display
            }
        }
    }
}
