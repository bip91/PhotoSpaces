// « Affichage »: the size of the text, the size of the photos, how they are
// grouped, and the kind of display (shown only when there is more than one:
// presentation/displays).
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    spacing: 6

    Btn { text: "A−"; quiet: true; tip: "Texte plus petit"; onClicked: page.display.changeFontSize(-1) }
    Btn { text: "A+"; quiet: true; tip: "Texte plus grand"; onClicked: page.display.changeFontSize(1) }

    Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 24; color: colours.border
                Layout.leftMargin: 6; Layout.rightMargin: 6 }

    // The photos' size: a small photo, the slider, a big photo. On the map,
    // its zoom: a small map, the slider, a big one.
    readonly property bool onMap: page.display.kind === "map"

    // The episodes (docs/maquette/Resume.html): a mosaic, beside the photos' size
    // (seeing wider); lit when shown, greyed where they cannot be. The grouping's
    // menu offers it in words too.
    Rectangle {
        id: mosaic
        visible: !onMap
        width: 30; height: 30; radius: 7
        opacity: page.display.summaryRefused ? 0.4 : 1
        color: page.display.summary ? colours.accent_light : colours.panel
        border.width: 1
        border.color: page.display.summary || mosaicArea.containsMouse ? colours.accent : colours.border_strong
        Grid {
            anchors.centerIn: parent
            columns: 2; spacing: 3
            Repeater {
                model: 4
                Rectangle { width: 6; height: 6; radius: 1.5
                            color: page.display.summary ? colours.accent_dark : colours.muted }
            }
        }
        MouseArea {
            id: mosaicArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: page.display.summaryRefused ? Qt.ArrowCursor : Qt.PointingHandCursor
            onClicked: if (!page.display.summaryRefused) page.display.toggleSummary()
            ToolTip.visible: containsMouse
            ToolTip.delay: 400
            ToolTip.text: page.display.summaryRefused ? page.display.summaryRefused
                          : page.display.summary ? "Toutes les photos"
                          : "Les épisodes : une case par voyage, fête, sortie, pour retrouver un souvenir"
        }
    }
    Item {
        width: 22; height: 22
        Rectangle {
            visible: !onMap
            anchors.centerIn: parent
            width: 12; height: 10; radius: 2
            color: "transparent"; border.color: colours.muted; border.width: 1.5
        }
        Image {
            visible: onMap
            anchors.centerIn: parent
            source: "image://icon/folded_map/" + colours.muted
            sourceSize: Qt.size(28, 28); width: 14; height: 14
        }
        MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor
                    onClicked: onMap ? page.map.stepZoom(-1) : page.display.stepPhotoSize(-1) }
    }
    Slider {
        id: size
        Layout.preferredWidth: 120; Layout.maximumWidth: 120; Layout.minimumWidth: 40
        Layout.fillWidth: true  // Shorter before the search is.
        from: onMap ? 2 : page.display.photoSizeMin
        to: onMap ? 18 : page.display.photoSizeMax
        stepSize: onMap ? 0.5 : 20
        snapMode: Slider.SnapAlways
        value: onMap ? page.map.zoom : page.display.photoSize
        focusPolicy: Qt.NoFocus
        onMoved: onMap ? page.map.setZoom(value) : page.display.setPhotoSize(value)
        hoverEnabled: true
        ToolTip.visible: hovered || pressed
        ToolTip.text: onMap ? "Plus près, plus loin (molette sur la carte)" : "Taille des photos (Ctrl + molette)"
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
    Item {
        width: 26; height: 22
        Rectangle {
            visible: !onMap
            anchors.centerIn: parent
            width: 20; height: 16; radius: 3
            color: "transparent"; border.color: colours.muted; border.width: 1.5
        }
        Image {
            visible: onMap
            anchors.centerIn: parent
            source: "image://icon/folded_map/" + colours.muted
            sourceSize: Qt.size(48, 48); width: 24; height: 24
        }
        MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor
                    onClicked: onMap ? page.map.stepZoom(1) : page.display.stepPhotoSize(1) }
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
    Segmented {
        visible: page.display.kinds.length > 1
        Layout.leftMargin: 8
        choices: page.display.kinds
        current: page.display.kind
        onPicked: (key) => page.display.setKind(key)
    }
}
