document.addEventListener('DOMContentLoaded', function() {
    // Обработка тестирования
    const assessmentForm = document.getElementById('assessment-form');
    if (assessmentForm) {
        assessmentForm.addEventListener('submit', function(e) {
            e.preventDefault();
            const formData = new FormData(this);
            const answers = {};
            
            formData.forEach((value, key) => {
                answers[key] = parseInt(value);
            });

            fetch('/submit_assessment', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({answers: answers})
            })
            .then(response => response.json())
            .then(data => {
                window.location.href = '/dashboard?results=' + encodeURIComponent(JSON.stringify(data));
            });
        });
    }

    // Генерация задания
    const generateBtn = document.getElementById('generate-task');
    if (generateBtn) {
        generateBtn.addEventListener('click', function() {
            fetch('/generate_task')
            .then(response => response.json())
            .then(data => {
                document.getElementById('task-result').innerHTML = `
                    <h4>Ваше задание:</h4>
                    <p>${data.task}</p>
                `;
            });
        });
    }
});