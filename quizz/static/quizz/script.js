$(document).ready(function() {
    $(".object-row").click(function() {
        var url = $(this).data("url");
        window.location.href = url;
    });
});

function confirmDelete() {
    return confirm("Are you sure you want to delete this element?");
}

function confirmChange() {
    return confirm("Are you sure you want to change this element?");
}

function toggleLabelColor(label,label_color) {
    var label = $(label);


    if (label.hasClass('label-grey')) {
        label.removeClass('label-grey').addClass(label_color);
    } else {
        label.removeClass(label_color).addClass('label-grey');
    }
}

function submitFormAjax() {
    console.log("submitFormAjax called");
    
    var form = $('#score-form');
    
    
    // Afficher le bandeau de chargement
    $('#loading-overlay').removeClass('d-none');

    $.ajax({
        
        type: form.attr('method'),
        url: form.attr('action'),
        data: form.serialize(),  // serialize the form data
        success: function(response) {
            $('#graph-container').html(response);
            
        },
        complete: function() {
            // Cacher le bandeau de chargement une fois le chargement terminé
            $('#loading-overlay').addClass('d-none');
        }
    });
}
        



/*var lectureId = "{{ lecture.id }}";  // Assurez-vous que vous passez l'ID de la lecture
var csrfToken = '{{ csrf_token }}';
var questions = [];

// Collecter toutes les questions et réponses à partir de la table
document.querySelectorAll('.question-item').forEach(function (row) {
    var questionText = row.querySelector('td:nth-child(1) input').value;
    var answerText = row.querySelector('td:nth-child(2) input').value;
    questions.push(questionText + '||' + answerText);
});

// Créer le corps de la requête pour le fetch
var body = new URLSearchParams();
body.append('lecture_id', lectureId);
questions.forEach(function(question) {
    body.append('questions[]', question);  // Ajouter chaque question individuellement
});

fetch("{% url 'add_all_questions' %}", {
    method: 'POST',
    headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-CSRFToken': csrfToken
    },
    body: body.toString()  // Convertir en chaîne pour l'envoyer correctement
})
.then(response => response.json())
.then(data => {
    if (data.status === 'success') {
        console.log("All questions added successfully:", data.message);
        clearAllQuestions();
    } else {
        console.error("Error adding all questions:", data.message);
    }
})
.catch(error => console.error('Error during fetch:', error));

function clearAllQuestions() {
    // Trouver toutes les lignes de questions et les supprimer
    document.querySelectorAll('.question-item').forEach(function (row) {
        row.remove();
    });
}*/


$(document).ready(function() {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    // Afficher le popup pendant 3 secondes
    $('.popup-message').fadeIn(100).delay(3000).fadeOut(1000);
    if(vh>=600 && vw>=400){
    $('.popup-image').delay(100).fadeIn(100).fadeOut(3000);
    stylePopupImage($('.popup-image')[0]);}
});

function stylePopupImage(img) {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    

    // 📍 Position aléatoire
    const x = Math.random() * (vw-400); // 200 = largeur approx image
    const y = 300 + Math.random() * (vh-500);

    img.style.left = `${x}px`;
    img.style.top = `${y}px`;

    // 🔄 Angle aléatoire (-30° à 30°)
    const angle = (Math.random() * 60) - 30;

    // 📏 Taille initiale aléatoire
    const startScale = 0.8 + Math.random() * 0.7; // 0.8 → 1.5

    // 📉 Taille finale (réduction)
    const endScale = 0.1;

    // On combine rotation + scale
    const initialTransform = `rotate(${angle}deg) scale(${startScale})`;
    const finalTransform = `rotate(${angle}deg) scale(${endScale})`;

    img.style.setProperty('--initial-transform', initialTransform);
    img.style.setProperty('--final-transform', finalTransform);

    // Lancer l’animation
    img.style.animation = `shrink 6s linear forwards`;
    
}

$(document).ready(function() {
    //alert('hello');
    const trophyContainers = document.querySelectorAll('.svg-container');
    
    trophyContainers.forEach(container => {
        const objects = container.querySelectorAll('object');
        const overlay = container.querySelector('.overlay-trophy');
        let loadedCount = 0;
    
        // Pour être sûr qu'on a bien les 3 objets attendus
        if (objects.length < 3) return;

        objects.forEach(obj => {
            if (obj.contentDocument) {
                loadedCount++;
            } else {
                obj.addEventListener('load', () => {
                    loadedCount++;
                });
            }
        });
        if (loadedCount === 3) {
                        overlay.style.opacity = "0";
                    }
        
        //objects.forEach(obj => {
        //        console.log(loadedCount);
        //        obj.addEventListener('load', () => {
        //            loadedCount++;
        //            if (loadedCount === 3) {
        //                overlay.style.opacity = "0";
        //            }
        //        });
        //});
    });
    });


document.addEventListener("DOMContentLoaded", function() {
  const toggle = document.querySelector(".navbar");
  const menu = document.querySelector(".navbar-toggling");

  toggle.addEventListener("click", function() {
    if (menu.style.display === "block") {
      menu.style.display = "none";
    } else {
      menu.style.display = "block";
    }
  });
});

function copyQuizLink(id) {
    const btn = document.getElementById("copyBtn");

    navigator.clipboard.writeText('https://www.brilliant-wings.com/quick_start/'+id).then(() => {
        btn.innerText = "Copied!";
    });
}

function shareTrophy(id,trophy_name,lecture_name,lecture_or_subject) {
    const btn = document.getElementById("shareBtn");

    navigator.clipboard.writeText('I got a '+trophy_name+' trophy for '+lecture_name+'. Can you do better?\nhttps://www.brilliant-wings.com/trophy/'+lecture_or_subject+'/'+id).then(() => {
        btn.innerText = "Copied!";
    });
}