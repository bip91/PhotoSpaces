// A bottom-bar tool given an action (quick/actions.py): its word, icon,
// tooltip, whether it is offered here and can be done now come from the
// action; a click runs it on the checked photos, or, when it has choices
// (« Noter » : 3, 2, 1 étoiles, aucune), opens them.
import QtQuick

Tool {
    id: tool
    property QtObject verb  // 'action' is taken by AbstractButton.
    visible: verb !== null && verb.shown
    enabled: verb !== null && verb.enabled
    text: verb ? verb.word + (verb.choices ? " ▾" : "") : ""
    glyph: verb ? verb.icon : ""
    tip: verb ? verb.tip : ""
    onClicked: verb.choices ? choices.show(verb.menu(), tool, true) : verb.trigger()
    MenuPopup { id: choices }
}
