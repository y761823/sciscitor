import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts


// The extract page: what goes in on the left, what comes back on the right.
// Nothing reaches the library before Save, and every point can be dropped
// first; the draft lives in the backend, so switching pages keeps it. The
// prompt is chosen above both halves and kept, so the next start begins where
// this one left off.
//
// The two halves take the page height together rather than sharing one column:
// a long passage can no longer push the points out of sight, and the points
// can no longer squeeze the passage into a slit.
Item {
    id: page

    // Muted text colour, handed down by the window so both pages match.
    property color mutedColor: "#808080"

    // What the last attempt to switch the prompt said.
    property string promptError: ""

    // Raised when the reader wants to rewrite the prompts from here.
    signal editPrompts()

    function run() {
        if (backend.extractBusy) {
            backend.stopExtract()
            return
        }
        backend.extract(sourceField.text.trim())
    }

    // The list is replaced whenever the settings page saves, so the highlight
    // follows the prompt the backend holds rather than the last click.
    Connections {
        target: backend

        function onPromptsChanged() {
            promptChoice.currentIndex = backend.activePromptIndex
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        // The library is opened once, at start: when it could not be, every
        // save from this page is refused, so the reason stands above them.
        Label {
            Layout.fillWidth: true
            visible: backend.libraryError.length > 0
            text: qsTr("The knowledge library could not be opened: %1").arg(backend.libraryError)
            color: "#b3261e"
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                text: qsTr("Prompt")
            }

            ComboBox {
                id: promptChoice
                Layout.fillWidth: true
                // The running request keeps the prompt it started with.
                enabled: !backend.extractBusy
                model: backend.promptNames
                currentIndex: backend.activePromptIndex
                onActivated: function (index) {
                    page.promptError = backend.selectPrompt(textAt(index))
                    if (page.promptError.length > 0)
                        currentIndex = backend.activePromptIndex
                }
            }

            Button {
                text: qsTr("Edit\u2026")
                onClicked: page.editPrompts()
            }
        }

        Label {
            Layout.fillWidth: true
            visible: page.promptError.length > 0
            text: page.promptError
            color: "#b3261e"
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // --- the passage that goes in -----------------------------
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                spacing: 8

                Label {
                    text: qsTr("Topic")
                }

                TextField {
                    id: topicField
                    Layout.fillWidth: true
                    placeholderText: qsTr("What this text is about")
                }

                // A TextArea is not scrollable on its own; it sits in a
                // ScrollView, which is also where its scrollbar lives.
                ScrollView {
                    id: sourceBox
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    // Pinned to the viewport: without it the view sizes itself
                    // from the wrapped text, which sizes itself from the view.
                    contentWidth: availableWidth
                    // Always in sight, so a long passage never looks cut short.
                    ScrollBar.vertical.policy: ScrollBar.AlwaysOn
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    TextArea {
                        id: sourceField
                        width: parent.width
                        wrapMode: TextArea.Wrap
                        selectByMouse: true
                        placeholderText: qsTr("Paste the text to split into knowledge points")
                    }
                }

                Button {
                    Layout.fillWidth: true
                    text: backend.extractBusy ? qsTr("Stop") : qsTr("Extract")
                    enabled: backend.extractBusy || sourceField.text.trim().length > 0
                    onClicked: page.run()
                }
            }

            // --- the points that come back ----------------------------
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Label {
                        text: qsTr("Points")
                        font.bold: true
                    }

                    Label {
                        Layout.fillWidth: true
                        text: qsTr("%1 to save").arg(backend.drafts.length)
                              + "  \u00b7  "
                              + qsTr("%1 in the library").arg(backend.libraryCount)
                        color: page.mutedColor
                        font.pixelSize: 12
                        horizontalAlignment: Text.AlignRight
                        elide: Text.ElideLeft
                    }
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

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ListView {
                        id: draftList
                        anchors.fill: parent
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
                                text: qsTr("Drop")
                                onClicked: backend.dropDraft(index)
                            }
                        }
                    }

                    // The empty half says what to do with it.
                    Label {
                        anchors.centerIn: parent
                        width: parent.width - 24
                        visible: backend.drafts.length === 0 && !backend.extractBusy
                        text: qsTr("Nothing yet. Paste a passage on the left and press Extract.")
                        color: page.mutedColor
                        font.pixelSize: 12
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Item {
                        Layout.fillWidth: true
                    }

                    Button {
                        text: qsTr("Save")
                        enabled: backend.drafts.length > 0 && topicField.text.trim().length > 0
                        onClicked: backend.saveDrafts(topicField.text)
                    }
                }
            }
        }
    }
}
