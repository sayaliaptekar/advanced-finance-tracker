new Chart(document.getElementById("pieChart"), {
    type: "pie",
    data: {
        labels: categories,
        datasets: [{
            data: amounts
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false
    }
});