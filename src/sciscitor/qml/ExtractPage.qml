import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The extract page: one pasted text in, a list of question/answer points out.
// Nothing reaches the library before Save, and every point can be dropped
// first; the draft lives in the backend, so switching pages keeps it.
Item {
    id: page

    // Muted text colour, handed down by the window so both pages match.
    property color mutedColor: "#808080"

    function run() {
        if (backend.extractBusy) {
            backend.stopExtract()
            return
        }
        backend.extract(sourceField.text.trim())
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: "Topic"
            }

            TextField {
                id: topicField
                Layout.fillWidth: true
                placeholderText: "What this text is about"
            }

            Button {
                text: backend.extractBusy ? "Stop" : "Extract"
                enabled: backend.extractBusy || sourceField.text.trim().length > 0
                onClicked: page.run()
            }
        }

        TextArea {
            id: sourceField
            Layout.fillWidth: true
            Layout.preferredHeight: 140
            wrapMode: TextArea.Wrap
            selectByMouse: true
            placeholderText: "Paste the text to split into knowledge points"
        }

        // While the request runs the page only counts the seconds: a
        // structured reply arrives whole, so there is nothing to stream.
        Label {
            Layout.fillWidth: true
            visible: backend.extractStatus.length > 0
            text: backend.extractStatus
            color: page.mutedColor
            font.pixelSize: 12
        }

        Label {
            Layout.fillWidth: true
            visible: backend.extractNotice.length > 0
            text: backend.extractNotice
            color: backend.extractFailed ? "#b3261e" : page.mutedColor
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }

        ListView {
            id: draftList
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 6
            model: backend.drafts
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}

            delegate: RowLayout {
                required property var modelData
                required property int index

                width: ListView.view.width
                spacing: 8

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Label {
                        Layout.fillWidth: true
                        text: modelData.question
                        font.bold: true
                        wrapMode: Text.Wrap
                    }

                    Label {
                        Layout.fillWidth: true
                        text: modelData.answer
                        color: page.mutedColor
                        wrapMode: Text.Wrap
                    }
                }

                Button {
                    Layout.alignment: Qt.AlignTop
                    text: "Drop"
                    onClicked: backend.dropDraft(index)
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                Layout.fillWidth: true
                text: backend.drafts.length + " to save  \u00b7  "
                      + backend.libraryCount + " in the library"
                color: page.mutedColor
                font.pixelSize: 12
            }

            Button {
                text: "Save"
                enabled: backend.drafts.length > 0 && topicField.text.trim().length > 0
                onClicked: backend.saveDrafts(topicField.text)
            }
        }
    }
}
