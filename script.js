function showVolunteer(){

document.getElementById("volunteer").style.display="block";

document.getElementById("admin").style.display="none";

document.querySelectorAll(".tab")[0].classList.add("active");

document.querySelectorAll(".tab")[1].classList.remove("active");

}

function showAdmin(){

document.getElementById("volunteer").style.display="none";

document.getElementById("admin").style.display="block";

document.querySelectorAll(".tab")[1].classList.add("active");

document.querySelectorAll(".tab")[0].classList.remove("active");

}

function volunteerLogin(){

let email=document.getElementById("volEmail").value;

let pass=document.getElementById("volPass").value;

if(email==="volunteer@nss.com" && pass==="12345"){

window.location.href="volunteer.html";

}
else{

alert("Invalid Volunteer Credentials");

}

}

function adminLogin(){

let user=document.getElementById("adminUser").value;

let pass=document.getElementById("adminPass").value;

if(user==="admin" && pass==="admin123"){

window.location.href="admin.html";

}
else{

alert("Invalid Admin Credentials");

}

}