(() => {
    const history = [];
    let messageCounter = 0;

    const chatBox = $("#chatbox");
    const chatForm = $("#chatform");
    const userInput = $("#user-question");
    const loadingIndicator = $("#loading");

    function createCodeBlock() {
        const container = $("<div class='code-container'/>");
        const button = $("<button type='button' class='copy-btn'/>").text("Copy").on("click", () => copyCode(button[0]));
        const pre = $("<pre/>");
        const code = $("<code class='language-sql'/>");
        pre.append(code);
        container.append(button, pre);
        return { container, code };
    }

    function copyCode(button) {
        const codeText = button.nextElementSibling.querySelector("code").innerText;
        navigator.clipboard.writeText(codeText).then(() => {
            button.textContent = "Copied!";
            button.classList.add("copied");
            setTimeout(() => {
                button.textContent = "Copy";
                button.classList.remove("copied");
            }, 1500);
        });
    }

    function appendUserMessage(message) {
        const timestamp = new Date().toLocaleTimeString();
        const wrapper = $("<div/>").addClass("d-flex flex-row justify-content-end mb-4 pt-1");
        const body = $("<p/>").addClass("small p-2 me-3 mb-1 text-white rounded-3 bg-primary").text(message);
        const ts = $("<p/>").addClass("small me-3 mb-3 rounded-3 text-muted d-flex justify-content-end").text(timestamp);
        wrapper.append($("<div/>").append(body, ts));
        chatBox.append(wrapper);
        chatBox.scrollTop(chatBox[0].scrollHeight);
        userInput.val("");
    }

    function appendChatbotMessage(answer, sqlQuery) {
        const timestamp = new Date().toLocaleTimeString();

        const wrapper = $("<div/>").addClass("d-flex flex-row justify-content-start");
        const body = $("<p/>").addClass("small p-2 ms-3 mb-1 rounded-3 bg-ai").css("white-space", "pre-wrap").text(answer);
        const ts = $("<p/>").addClass("small ms-3 mb-3 rounded-3 text-muted").text(timestamp);
        wrapper.append($("<div/>").append(body, ts));
        chatBox.append(wrapper);

        if (sqlQuery) {
            const { container, code } = createCodeBlock();
            code.text(sqlQuery);
            Prism.highlightElement(code[0]);
            chatBox.append(container);
        }

        chatBox.scrollTop(chatBox[0].scrollHeight);
    }

    chatForm.submit((e) => {
        e.preventDefault();
        loadingIndicator.toggleClass("d-none");

        const message = userInput.val();
        appendUserMessage(message);

        const ws = new WebSocket("wss://WEBSOCKET URL GOES HERE");

        let accumulatedAnswer = "";
        let sqlQuery = "";

        const messageId = `response-${messageCounter}`;
        const messageWrapper = $("<div/>").addClass("d-flex flex-row justify-content-start");
        const messageBody = $("<p/>").attr("id", messageId).addClass("small p-2 ms-3 mb-1 rounded-3 bg-ai").css("white-space", "pre-wrap");
        const messageTimestamp = $("<p/>").addClass("small ms-3 mb-3 rounded-3 text-muted");
        messageWrapper.append($("<div/>").append(messageBody, messageTimestamp));
        chatBox.append(messageWrapper);

        ws.onopen = () => ws.send(JSON.stringify({ action: "sendMessage", message, history }));
        console.log("WebSocket open");

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);

            // Stream chunks if available
            if (data.chunk && !data.done) {
                accumulatedAnswer += data.chunk;
                $(`#${messageId}`).text(accumulatedAnswer);
            }

            // Full response overrides streaming
            if (data.response) {
                accumulatedAnswer = data.response.output.text;
                $(`#${messageId}`).text(accumulatedAnswer);

                // Capture SQL if present
                const sqlLocation = data.response?.citations?.[0]?.retrievedReferences?.[0]?.location?.sqlLocation?.query;
                if (sqlLocation) sqlQuery = sqlLocation;
            }

            // On done, append SQL block if exists
            if (data.done) {
                if (sqlQuery) {
                    const { container, code } = createCodeBlock();
                    code.text(sqlQuery);
                    Prism.highlightElement(code[0]);
                    chatBox.append(container);
                }

                messageTimestamp.text(new Date().toLocaleTimeString());
                chatBox.scrollTop(chatBox[0].scrollHeight);
                loadingIndicator.toggleClass("d-none");

                history.push({ user: message, assistant: accumulatedAnswer });
                messageCounter++;
                console.log("WebSocket closed");
            }
        };

        ws.onerror = (err) => console.error("WebSocket error:", err);
    });
})();
