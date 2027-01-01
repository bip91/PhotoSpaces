// Filled from its start, or from its middle where it goes both ways (a retouch: 0 in the middle).
import QtQuick
import QtQuick.Templates as T

T.Slider {
    id: slider
    implicitWidth: 120
    implicitHeight: 24
    padding: 3
    hoverEnabled: true
    readonly property real start: from < 0 && to > 0 ? -from / (to - from) : 0
    background: Rectangle {
        x: slider.leftPadding
        y: slider.topPadding + slider.availableHeight / 2 - height / 2
        width: slider.availableWidth; height: 4; radius: 2
        color: colours.track
        Rectangle {
            x: Math.min(slider.start, slider.visualPosition) * parent.width
            width: Math.abs(slider.visualPosition - slider.start) * parent.width
            height: parent.height; radius: 2
            color: colours.accent
        }
    }
    handle: Rectangle {
        x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
        y: slider.topPadding + slider.availableHeight / 2 - height / 2
        width: 18; height: 18; radius: 9
        color: slider.pressed ? colours.accent_light : colours.panel
        border.color: colours.accent; border.width: slider.hovered || slider.pressed ? 3 : 2
    }
}
