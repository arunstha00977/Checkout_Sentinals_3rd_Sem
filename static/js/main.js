// Checkout Sentinels front-end scripts.
// These checks give quick feedback in the browser. The server checks everything again,
// because anyone can turn JavaScript off or send requests without the browser.

// ----- Validation rules for each form -----
const rules = {
    username: (v) => /^[A-Za-z0-9_]{3,30}$/.test(v) || "3-30 letters, numbers or underscores.",
    email: (v) => /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(v) || "Enter a valid email address.",
    password: (v) => passwordProblems(v).length === 0 || passwordProblems(v)[0],
    confirm: (v, form) => v === form.password.value || "Passwords do not match.",
    full_name: (v) => /^[A-Za-z][A-Za-z .'-]{1,99}$/.test(v) || "Enter your full name (letters only).",
    phone: (v) => /^(98|97)\d{8}$/.test(v) || "10 digits starting with 98 or 97.",
    address: (v) => (v.length >= 10 && v.length <= 255) || "Address must be 10-255 characters.",
    name: (v) => (v.length >= 2 && v.length <= 100) || "Name must be 2-100 characters.",
    price: (v) => (v !== "" && Number(v) >= 0) || "Price must be 0 or more.",
    stock: (v) => (Number.isInteger(Number(v)) && v !== "" && Number(v) >= 0) || "Stock must be a whole number, 0 or more.",
};

// Which fields to check on which form (the form's data-validate attribute)
const formFields = {
    register: ["username", "email", "password", "confirm"],
    login: [],
    checkout: ["full_name", "phone", "address"],
    product: ["name", "price", "stock"],
};

function passwordProblems(pw) {
    const checks = [
        [pw.length >= 8, "At least 8 characters."],
        [/[A-Z]/.test(pw), "Add an uppercase letter."],
        [/[a-z]/.test(pw), "Add a lowercase letter."],
        [/\d/.test(pw), "Add a number."],
        [/[^A-Za-z0-9]/.test(pw), "Add a symbol, like ! or @."],
    ];
    return checks.filter(([ok]) => !ok).map(([, message]) => message);
}

function showError(input, message) {
    clearError(input);
    input.classList.add("invalid");
    const span = document.createElement("span");
    span.className = "field-error";
    span.textContent = message;          // textContent, not innerHTML, so nothing is run as HTML
    input.insertAdjacentElement("afterend", span);
}

function clearError(input) {
    input.classList.remove("invalid");
    const next = input.nextElementSibling;
    if (next && next.classList.contains("field-error")) next.remove();
}

function validateField(input, form) {
    const rule = rules[input.name];
    if (!rule) return true;
    const result = rule(input.value.trim(), form);
    if (result === true) {
        clearError(input);
        return true;
    }
    showError(input, result);
    return false;
}

document.querySelectorAll("form[data-validate]").forEach((form) => {
    const fields = (formFields[form.dataset.validate] || [])
        .map((name) => form.elements[name])
        .filter(Boolean);

    fields.forEach((input) => input.addEventListener("blur", () => validateField(input, form)));

    form.addEventListener("submit", (event) => {
        const allValid = fields.map((input) => validateField(input, form)).every(Boolean);
        if (!allValid) event.preventDefault();
    });
});

// ----- Password strength meter on the register page -----
const passwordInput = document.querySelector('form[data-validate="register"] #password');
const strength = document.getElementById("strength");
if (passwordInput && strength) {
    passwordInput.addEventListener("input", () => {
        const score = 5 - passwordProblems(passwordInput.value).length;
        const labels = ["Very weak", "Very weak", "Weak", "Fair", "Good", "Strong"];
        strength.textContent = passwordInput.value ? `Strength: ${labels[score]}` : "";
    });
}

// ----- Confirm before deleting or cancelling -----
// (No inline onclick="" because our Content Security Policy blocks inline scripts.)
document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        if (!confirm(form.dataset.confirm)) event.preventDefault();
    });
});

// ----- Hide success / info messages after a few seconds -----
setTimeout(() => {
    document.querySelectorAll(".flash-success, .flash-info").forEach((el) => el.remove());
}, 5000);
