import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


Item {
    id: bubble

    required property int index
    required property string role
    required property string text

    // True while this row is the one receiving chunks.
    property bool streaming: false

    readonly property bool isError: bubble.role === "error"

    implicitHeight: layout.implicitHeight
    implicitWidth: layout.implicitWidth
    width: ListView.view ? ListView.view.width : implicitWidth

    ColumnLayout {
        id: layout
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        spacing: 4

        Label {
            text: bubble.role === "user" ? "You"
                : bubble.role === "assistant" ? "Assistant" : "Error"
            font.bold: true
            color: bubble.isError ? "#b3261e" : palette.mid
        }

        TextEdit {
            Layout.fillWidth: true
            Layout.preferredHeight: contentHeight

            // An empty reply is still on its way, so show something in place.
            text: bubble.text.length > 0 ? bubble.text : (bubble.streaming ? "\u2026" : "")
            textFormat: bubble.role === "user" ? TextEdit.PlainText : TextEdit.MarkdownText
            wrapMode: TextEdit.Wrap
            readOnly: true
            selectByMouse: true
            color: bubble.isError ? "#b3261e" : "black"
        }
    }
}