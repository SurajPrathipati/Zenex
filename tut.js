const topics = {
    cse: ["Data Structures", "Operating Systems", "Web Development"],
    ece: ["Digital Electronics", "Microprocessors", "Communication Systems"],
    mech: ["Thermodynamics", "Fluid Mechanics", "Machine Design"],
    Government_Services: ["UPSC","NTA"]
};

function loadTopics() {
    const branch = document.getElementById("branch").value;
    const topicsDropdown = document.getElementById("topics");
    topicsDropdown.innerHTML = topics[branch].map(topic => `<option value="${topic}">${topic}</option>`).join("");
    document.getElementById("topics-container").classList.remove("hidden");
}

function redirectToResources() {
    let topic = document.getElementById("branch").value;
    if (topic) {
        window.location.href = `resources.html?branch=${encodeURIComponent(branch)}`;
    } else {
        alert("Please select a branch.");
    }
}

