// A bottom-bar tool given an action (quick/actions.py): its word, icon,
// tooltip, whether it is offered here and can be done now come from the
// action; a click runs it on the checked photos.
import QtQuick

Tool {
    id: tool
    property QtObject verb  // 'action' is taken by AbstractButton.
    visible: verb !== null && verb.shown
    enabled: verb !== null && verb.enabled
    text: verb ? verb.word : ""
    glyph: verb ? verb.icon : ""
    tip: verb ? verb.tip : ""
    onClicked: verb.trigger()
}
