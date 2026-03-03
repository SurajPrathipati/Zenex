document.addEventListener("DOMContentLoaded", function() {
    const branches = {
        "Computer Science": {
            "Programming in C": [
                { name: "Learn C - GeeksforGeeks", link: "https://www.geeksforgeeks.org/c-programming-language/" },
                { name: "C Programming - Tutorialspoint", link: "https://www.tutorialspoint.com/cprogramming/" }
            ],
            "Data Structures": [
                { name: "Data Structures - GeeksforGeeks", link: "https://www.geeksforgeeks.org/data-structures/" },
                { name: "DSA Course - Coursera", link: "https://www.coursera.org/specializations/data-structures-algorithms" }
            ]
        },
        "Mechanical Engineering": {
            "Thermodynamics": [
                { name: "MIT Thermodynamics Course", link: "https://ocw.mit.edu/courses/mechanical-engineering/2-005-thermodynamics-and-energy-spring-2011/" },
                { name: "Thermodynamics - Khan Academy", link: "https://www.khanacademy.org/science/physics/thermodynamics" }
            ],
            "Fluid Mechanics": [
                { name: "Fluid Mechanics - OpenStax", link: "https://openstax.org/books/college-physics/pages/14-1-fluids-pressure-and-density" }
            ]
        },
        "Electronics and Communication Engineering": {
            "Digital Electronics": [
                { name: "Digital Electronics - NPTEL", link: "https://nptel.ac.in/courses/108/105/108105132/" },
                { name: "Digital Circuits - GeeksforGeeks", link: "https://www.geeksforgeeks.org/digital-electronics-logic-design-tutorials/" }
            ],
            "Microprocessors": [
                { name: "8085 Microprocessor - TutorialsPoint", link: "https://www.tutorialspoint.com/microprocessor/microprocessor_overview.htm" }
            ]
        }
    };

    const branchesContainer = document.getElementById("study-materials");

    Object.keys(branches).forEach(branch => {
        const branchElement = document.createElement("div");
        branchElement.className = "branch";
        branchElement.textContent = branch;
        branchesContainer.appendChild(branchElement);

        const topicsContainer = document.createElement("div");
        topicsContainer.style.display = "none";

        Object.keys(branches[branch]).forEach(topic => {
            const topicElement = document.createElement("div");
            topicElement.className = "topic";
            topicElement.textContent = topic;
            topicsContainer.appendChild(topicElement);

            const resourceList = document.createElement("ul");
            resourceList.className = "resource-list";

            branches[branch][topic].forEach(resource => {
                const li = document.createElement("li");
                li.className = "resource-item";
                li.innerHTML = `<span>${resource.name}</span> <a href="${resource.link}" target="_blank">Open</a>`;
                resourceList.appendChild(li);
            });

            topicsContainer.appendChild(resourceList);

            topicElement.addEventListener("click", function() {
                resourceList.style.display = resourceList.style.display === "none" ? "block" : "none";
            });
        });

        branchesContainer.appendChild(topicsContainer);

        branchElement.addEventListener("click", function() {
            topicsContainer.style.display = topicsContainer.style.display === "none" ? "block" : "none";
        });
    });
});