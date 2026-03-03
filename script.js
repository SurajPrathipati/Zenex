document.getElementById("testForm").addEventListener("submit", function(event) {
    event.preventDefault(); // Prevents form submission

    // Get user inputs
    let topic = document.getElementById("topic").value;
    let level = document.getElementById("level").value;
    let duration = document.getElementById("duration").value;

    // Store user preferences in localStorage (to pass to test page)
    localStorage.setItem("selectedTopic", topic);
    localStorage.setItem("selectedLevel", level);
    localStorage.setItem("selectedDuration", duration);

    // Redirect to test page
    window.location.href = "test.html";
});