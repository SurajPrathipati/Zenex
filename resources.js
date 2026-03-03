document.addEventListener("DOMContentLoaded", function () {
    const flashcardsData = {
        "C": [
            { question: "What is a pointer?", answer: "A pointer stores the address of another variable." },
            { question: "What is malloc() used for?", answer: "malloc() dynamically allocates memory at runtime." },
            { question: "What is the difference between array and pointer?", answer: "An array is a fixed-size data structure, while a pointer can dynamically point to any address." },
            { question: "What is a NULL pointer?", answer: "A pointer that does not point to any valid memory location." },
            { question: "What is a function pointer?", answer: "A pointer that stores the address of a function." },
            { question: "What is the difference between == and === in C?", answer: "C does not have ===; only == is used for comparison." }
            ],
        
        "OS": [
            { question: "What is a process?", answer: "A process is a program in execution." },
            { question: "What is deadlock?", answer: "Deadlock occurs when processes wait indefinitely for resources." },
            { question: "What is a thread?", answer: "A thread is a lightweight process within a process." },
            { question: "What is paging in OS?", answer: "Paging is a memory management scheme that eliminates fragmentation." },
            { question: "What is CPU scheduling?", answer: "It determines which process runs next in a multiprogramming system." },
            { question: "What is an interrupt?", answer: "A signal that temporarily halts CPU execution to handle an event." }
            
        ],
        "Data Structures": [
            { question: "What is a stack?", answer: "A stack follows Last In, First Out (LIFO) principle." },
            { question: "What is a queue?", answer: "A queue follows First In, First Out (FIFO) principle." },
            { question: "What is a linked list?", answer: "A collection of nodes connected via pointers." },
            { question: "What is a binary tree?", answer: "A tree data structure where each node has at most two children." },
            { question: "What is a hash table?", answer: "A data structure that maps keys to values for quick lookup." },
            { question: "What is dynamic memory allocation?", answer: "Allocating memory during runtime using malloc(), calloc(), etc." }
        ],
        "DSA": [
                { question: "What is Big-O notation?", answer: "Big-O notation describes the worst-case complexity of an algorithm." },
                { question: "What is a binary search?", answer: "Binary search is an efficient searching algorithm." },
                { question: "What is recursion?", answer: "A function that calls itself to solve a problem." },
                { question: "What is a sorting algorithm?", answer: "An algorithm that arranges data in a specific order." },
                { question: "What is graph traversal?", answer: "Exploring nodes in a graph using BFS or DFS." },
                { question: "What is a heap?", answer: "A special tree-based structure that satisfies the heap property." }
            ],
            "Python": [
                { question: "What is Python?", answer: "Python is an interpreted, high-level programming language." },
                { question: "What is PEP 8?", answer: "PEP 8 is a style guide for Python code." },
                { question: "What is a dictionary in Python?", answer: "A collection of key-value pairs." },
                { question: "What is a lambda function?", answer: "An anonymous function defined with the lambda keyword." },
                { question: "What is list comprehension?", answer: "A concise way to create lists in Python." },
                { question: "What is the difference between tuple and list?", answer: "A tuple is immutable, while a list is mutable." }
            ],
            "Web Development": [
                { question: "What is HTML?", answer: "HTML stands for HyperText Markup Language." },
                { question: "What is CSS?", answer: "CSS is used to style HTML elements." },
                { question: "What is JavaScript?", answer: "A scripting language for making web pages interactive." },
                { question: "What is responsive design?", answer: "Designing web pages to work on different screen sizes." },
                { question: "What is an API?", answer: "An interface that allows applications to communicate with each other." },
                { question: "What is HTTP?", answer: "HyperText Transfer Protocol used for communication over the web." }
            ]
    };

    const videoData = {
        "C": ["https://www.youtube.com/embed/aZb0iu4uGwA"],
        "OS": ["https://www.youtube.com/embed/ty31jQe2ZLA"],
        "Data Structures": ["https://www.youtube.com/embed/L0bG4pntaV8"],
        "DSA":["https://www.youtube.com/embed/8hly31xKli0"],
        "Python":["https://www.youtube.com/embed/fHKPQEVCX-s"],
        "Web Development":["https://www.youtube.com/embed/zJSY8tbf_ys"]
    };

    const flashcardsContainer = document.getElementById("flashcards");
    const videosContainer = document.getElementById("videos");
    const resourceTitle = document.getElementById("resource-title");

    // Function to update flashcards & videos dynamically
    function updateResources(subtopic) {
        resourceTitle.textContent = `Resources for ${subtopic}`;

        // Clear previous content
        flashcardsContainer.innerHTML = "";
        videosContainer.innerHTML = "";

        // Generate flashcards
        if (flashcardsData[subtopic]) {
            flashcardsData[subtopic].forEach(card => {
                let cardElement = document.createElement("div");
                cardElement.classList.add("flashcard");
                cardElement.textContent = card.question;
                cardElement.onclick = function () {
                    cardElement.textContent = (cardElement.textContent === card.question) ? card.answer : card.question;
                    cardElement.classList.toggle("flipped");
                };
                flashcardsContainer.appendChild(cardElement);
            });
        } else {
            flashcardsContainer.innerHTML = "<p>No flashcards available.</p>";
        }

        // Generate video resources
        if (videoData[subtopic]) {
            videoData[subtopic].forEach(url => {
                let iframe = document.createElement("iframe");
                iframe.className = "video";
                iframe.src = url;
                iframe.width = "100%";
                iframe.height = "200px";
                iframe.allowFullscreen = true;
                videosContainer.appendChild(iframe);
            });
        } else {
            videosContainer.innerHTML = "<p>No videos available.</p>";
        }
    }

    // Listen for topic selection
    document.addEventListener("click", function (event) {
        if (event.target.classList.contains("topic-btn")) {
            let selectedTopic = event.target.textContent;
            updateResources(selectedTopic);
        }
    });
});