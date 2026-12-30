// An action said as a link (« Tout cocher »), beside what it is about.
import QtQuick

Txt {
    id: link
    property QtObject verb
    visible: verb !== null && verb.shown
    text: verb ? verb.name : ""
    color: colours.accent
    font.underline: true
    font.pixelSize: page.display.fontSize - 2
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Keys.onReturnPressed: verb.trigger()
    Keys.onSpacePressed: verb.trigger()
    MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor
                onClicked: link.verb.trigger() }
}
