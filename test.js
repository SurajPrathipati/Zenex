// Sample Questions Based on Topic & Difficulty
const questionBank = {
    "c": {
        "easy": [
            { q: "Which symbol is used to end a statement in C?", options: [";", " :", ".", ","], answer: ";" },
            { q: "Which function is used to print output in C?", options: ["print()", "display()", "printf()", "show()"], answer: " printf()" },
            { q: "Which keyword is used to define a constant in C?", options: ["const", "define", "constant", "fixed"], answer: "const" },
            { q: "Which loop is guaranteed to execute at least once?", options: ["for", " while", "do-while", "switch"], answer: " do-while" },
            { q: "Which operator is used for bitwise AND in C?", options: ["&", " |", " ^", "&&"], answer: "&" },
            { q: "What is the default return type of `main()` in C?", options: [" void", "int", "float", "char"], answer: "int" },
            { q: "Which function is used to take input from the user?", options: ["input()", "read()", "scanf()", "get()"], answer: "scanf()" },
            { q: "What does `sizeof(int)` return in a 32-bit system?", options: ["2", "4", " 8", "Depends"], answer: "4" },
            { q: "Which data type is used for single characters?", options: ["char", "int", "string", "float"], answer: "char" },
            { q: "What is the purpose of `return 0;` in `main()`?", options: ["To return an error", " To indicate success", "To exit the program", "No purpose"], answer: " To indicate success" }
        ],    
        "medium": [
            { q: "What is the size of an `int` in C (32-bit system)?", options: ["2 bytes", "4 bytes", "8 bytes", "Depends on Compiler"], answer: "4 bytes" },
            { q: "Which header file is required for `malloc()` function?", options: ["stdlib.h", "stdio.h", "math.h", "string.h"], answer: "stdlib.h" },
            { q: "Which function is used to compare two strings?", options: ["strcmp()", "strcomp()", "compare()", "equals()"], answer: "strcmp()" },
            { q: "What is the return type of `sizeof` operator?", options: ["int", "long", "unsigned int", "size_t"], answer: "size_t" },
            { q: "Which function converts string to an integer?", options: ["stoi()", "toInt()", "atoi()", "strtoint()"], answer: "atoi()" },
            { q: "Which format specifier is used for long integers?", options: ["%ld", "%d", "%li", "%lu"], answer: "%ld" },
            { q: "What does `free()` do in C?", options: ["Allocates memory", "Deallocates memory", "Copies memory", "Prints memory"], answer: "Deallocates memory" },
            { q: "Which function is used to copy a string?", options: ["strcpy()", "copy()", "strdup()", "strcopy()"], answer: "strcpy()" },
            { q: "What is the output of `printf(\"%c\", 65);`?", options: ["A", "65", "Error", "None"], answer: "A" },
            { q: "Which keyword is used for pointers?", options: ["ptr", "*", "&", "^"], answer: "B)*" }
        ],
        "hard": [
            { q: "Which data structure is used in recursion?", options: ["Queue", "Stack", "Array", "Linked List"], answer: "Stack" },
            { q: "What is the output of `printf(\"%d\", 'A');`?", options: ["A", "65", "Error", "None"], answer: "65" },
            { q: "What is the result of `sizeof(NULL)` in C?", options: ["0", "1", "2", "Depends on Compiler"], answer: "Depends on Compiler" },
            { q: "Which of the following is not a storage class in C?", options: ["auto", "static", "register", "private"], answer: "private" },
            { q: "What is the default value of an uninitialized local variable?", options: ["0", "Garbage Value", "NULL", "Depends on OS"], answer: "Garbage Value" },
            { q: "Which sorting algorithm has the best average case time complexity?", options: ["Bubble Sort", "BQuick Sort", "Insertion Sort", "Selection Sort"], answer: "Quick Sort" },
            { q: "What does `volatile` keyword do?", options: ["Prevents optimization", "Allocates memory", "Frees memory", "Declares static variable"], answer: "Prevents optimization" },
            { q: "Which operator is used for address-of in C?", options: ["*", "&", "^", "#"], answer: "&" },
            { q: "What is the output of `printf(\"%d\", sizeof(int));` on a 64-bit system?", options: ["2", "4", "8", "Depends"], answer: "4" },
            { q: "Which function is used to allocate memory in C?", options: ["malloc()", "calloc()", "realloc()", "All of the above"], answer: "All of the above" }
        ]
    },

    "data-structures": {
        "easy": [
            { q: "Which data structure follows FIFO (First In, First Out)?", options: ["Stack", "Queue", "Tree", "Graph"], answer: "Queue" },
            { q: "Which of the following is a linear data structure?", options: ["Graph", "Tree", "Array", "Heap"], answer: "Array" },
            { q: "What is the worst-case time complexity of searching in an array?", options: ["O(1)", "O(log n)", "O(n)", "O(n log n)"], answer: "O(n)" },
            { q: "Which data structure is used for recursion?", options: ["Queue", "Stack", "Linked List", "Array"], answer: "Stack" },
            { q: "Which of the following operations is the fastest in an array?", options: ["Insertion", "Deletion", "Accessing an element", "Searching"], answer: "Accessing an element" },
            { q: "Which function is used to insert an element at the end of a queue?", options: ["enqueue()", "push()", "insert()", "append()"], answer: "enqueue()" },
            { q: "A linked list consists of:", options: ["Nodes", "Arrays", "Stacks", "Graphs"], answer: "Nodes" },
            { q: "What is the main advantage of a linked list over an array?", options: ["Faster access time", "Dynamic memory allocation", "Fixed size", "Less memory usage"], answer: "Dynamic memory allocation" },
            { q: "Which of the following is a self-balancing tree?", options: ["Binary Search Tree", "AVL Tree", "Heap", "Graph"], answer: "AVL Tree" },
            { q: "Which data structure is used to implement a LIFO order?", options: ["Queue", "Stack", "Heap", "Graph"], answer: "Stack" }
        ],
        "medium": [
            { q: "Which sorting algorithm has the best average-case time complexity?", options: ["Bubble Sort", "Quick Sort", "Selection Sort", "Insertion Sort"], answer: "Quick Sort" },
            { q: "Which data structure is used to implement priority queues?", options: ["Stack", "Queue", "Heap", "Linked List"], answer: "Heap" },
            { q: "Which traversal technique is used in Breadth-First Search (BFS)?", options: ["Stack", "Queue", "Heap", "Linked List"], answer: "Queue" },
            { q: "What is the space complexity of a recursive function with n recursive calls?", options: ["O(1)", "O(n)", "O(log n)", "O(n log n)"], answer: "O(n)" },
            { q: "Which data structure is used for Depth-First Search (DFS)?", options: ["Queue", "Stack", "Heap", "Graph"], answer: "Stack" },
            { q: "Which data structure is best suited for implementing undo operations?", options: ["Queue", "Stack", "Heap", "Linked List"], answer: "Stack" },
            { q: "Which algorithm is used for finding the shortest path in a weighted graph?", options: ["Dijkstra’s Algorithm", "Prim’s Algorithm", "Kruskal’s Algorithm", "Floyd-Warshall Algorithm"], answer: "Dijkstra’s Algorithm" },
            { q: "Which sorting algorithm is NOT comparison-based?", options: ["Merge Sort", "Heap Sort", "Quick Sort", "Radix Sort"], answer: "Radix Sort" },
            { q: "In a binary tree, how many children can a node have at most?", options: ["1", "2", "3", "Unlimited"], answer: "2" },
            { q: "Which of the following is NOT an application of stacks?", options: ["Expression Evaluation", "Backtracking", "Recursion", "CPU Scheduling"], answer: "CPU Scheduling" }
        ],
        "hard": [
            { q: "Which data structure is used for memory allocation in OS?", options: ["Queue", "Stack", "Heap", "Graph"], answer: "Heap" },
            { q: "What is the time complexity of the best case in Quick Sort?", options: ["O(n)", "O(n log n)", "O(n^2)", "O(1)"], answer: "O(n log n)" },
            { q: "Which algorithm is used to find bridges in a graph?", options: ["Kruskal’s Algorithm", "Tarjan’s Algorithm", "Floyd-Warshall Algorithm", "Dijkstra’s Algorithm"], answer: "Tarjan’s Algorithm" },
            { q: "Which data structure is used in a B-TREE?", options: ["Stack", "Queue", "Heap", "Self-balancing Search Tree"], answer: "Self-balancing Search Tree" },
            { q: "Which hashing technique avoids collision using linked lists?", options: ["Linear Probing", "Quadratic Probing", "Double Hashing", "Chaining"], answer: "Chaining" },
            { q: "What is the worst-case time complexity of a binary search?", options: ["O(1)", "O(n)", "O(log n)", "O(n log n)"], answer: "O(log n)" },
            { q: "Which graph traversal algorithm is used in shortest path algorithms?", options: ["DFS", "BFS", "Prim's Algorithm", "Kruskal's Algorithm"], answer: "BFS" },
            { q: "Which data structure is used to solve the 'nearest greater element' problem?", options: ["Queue", "Heap", "Stack", "Graph"], answer: "Stack" },
            { q: "Which sorting algorithm has a worst-case time complexity of O(n log n)?", options: ["Bubble Sort", "Insertion Sort", "Merge Sort", "Quick Sort"], answer: "Merge Sort" },
            { q: "Which data structure is commonly used for implementing a cache?", options: ["Stack", "Queue", "Hash Table", "Linked List"], answer: "Hash Table" }
        ]
    }    
};
// Get stored values
let topic = localStorage.getItem("selectedTopic");
let level = localStorage.getItem("selectedLevel");
let duration = parseInt(localStorage.getItem("selectedDuration"));

// Set page title
document.getElementById("testTitle").innerText = `Test on ${topic.toUpperCase()} (${level.toUpperCase()})`;

// Timer
let timeLeft = duration * 60; // Convert minutes to seconds
document.getElementById("timeLeft").innerText = formatTime(timeLeft);

let timerInterval = setInterval(() => {
    timeLeft--;
    document.getElementById("timeLeft").innerText = formatTime(timeLeft);
    if (timeLeft <= 0) {
        clearInterval(timerInterval);
        submitTest();
    }
}, 1000);

// Function to format time in MM:SS format
function formatTime(seconds) {
    let minutes = Math.floor(seconds / 60);
    let secs = seconds % 60;
    return `${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

// Load Questions (No Duplicate Questions)
let questions = [...questionBank[topic][level]].sort(() => Math.random() - 0.5).slice(0, 10);

// Display Questions
let quizForm = document.getElementById("quizForm");
quizForm.innerHTML = ""; // Clear previous questions

questions.forEach((q, index) => {
    let questionHTML = `<p><strong>${index + 1}. ${q.q}</strong></p>`;
    let optionLabels = ["A", "B", "C", "D"]; // Assign A, B, C, D to options

    q.options.forEach((option, i) => {
        questionHTML += `
            <label style="display: block; margin: 5px 0;">
                <input type="radio" name="q${index}" value="${option}">
                ${optionLabels[i]}. ${option}
            </label>
        `;
    });

    questionHTML += `<p id="feedback${index}" style="font-weight: bold;"></p>`; // Feedback area
    quizForm.innerHTML += questionHTML;
});

// Submit Test
document.getElementById("submitTest").addEventListener("click", submitTest);

function submitTest() {
    clearInterval(timerInterval);

    let score = 0;
    questions.forEach((q, index) => {
        let selectedAnswer = document.querySelector(`input[name="q${index}"]:checked`);
        let feedback = document.getElementById(`feedback${index}`);

        if (selectedAnswer) {
            if (selectedAnswer.value.trim() === q.answer.trim()) {
                feedback.innerHTML = `✅ Correct!`;
                feedback.style.color = "green"; // Correct answer in green
                score++;
            } else {
                feedback.innerHTML = `❌ Incorrect! <br> <span style="color:green;">✔ Correct Answer: ${q.answer}</span>`;
                feedback.style.color = "red"; // Incorrect answer in red
            }
        } else {
            feedback.innerHTML = `❌ No Answer Selected <br> <span style="color:green;">✔ Correct Answer:${q.answer}</span>`;
            feedback.style.color = "red"; // No answer also marked in red
        }
    });

    document.getElementById("result").innerHTML = `<h3>Your Score: ${score} / ${questions.length}</h3>`;
    document.getElementById("result").classList.remove("hidden");
}
