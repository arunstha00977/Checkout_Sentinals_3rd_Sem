// Checkout Sentinels front-end scripts.
// These checks give quick feedback in the browser. The server checks everything again,
// because anyone can turn JavaScript off or send requests without the browser.

document.body.classList.add("js");      // CSS uses this to hide fallbacks for visitors without JavaScript

// ----- Validation rules for each form -----
const rules = {
    username: (v) => /^[A-Za-z0-9_]{3,30}$/.test(v) || "3-30 letters, numbers or underscores.",
    email: (v) => /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(v) || "Enter a valid email address.",
    password: (v) => passwordProblems(v).length === 0 || passwordProblems(v)[0],
    confirm: (v, form) => v === form.password.value || "Passwords do not match.",
    current_password: (v) => v !== "" || "Enter your current password.",
    full_name: (v) => /^[A-Za-z][A-Za-z .'-]{1,99}$/.test(v) || "Enter your full name (letters only).",
    phone: (v) => /^(98|97)\d{8}$/.test(v) || "10 digits starting with 98 or 97.",
    address: (v) => (v.length >= 10 && v.length <= 255) || "Address must be 10-255 characters.",
    message: (v) => (v.length >= 10 && v.length <= 2000) || "Message must be 10-2000 characters.",
    name: (v) => (v.length >= 2 && v.length <= 100) || "Name must be 2-100 characters.",
    price: (v) => (v !== "" && Number(v) >= 0) || "Price must be 0 or more.",
    sale_price: (v, form) => v === "" || (Number(v) > 0 && Number(v) < Number(form.price.value)) || "Must be above 0 and lower than the normal price.",
    stock: (v) => (Number.isInteger(Number(v)) && v !== "" && Number(v) >= 0) || "Stock must be a whole number, 0 or more.",
    code: (v) => /^[A-Za-z0-9]{3,20}$/.test(v) || "3-20 letters or numbers, with no spaces.",
    discount_value: (v, form) => {
        const highest = form.discount_type.value === "percent" ? 90 : 100000;
        return (Number(v) > 0 && Number(v) <= highest) || `Must be above 0 and at most ${highest}.`;
    },
    min_order: (v, form) => form.discount_type.value !== "fixed" || Number(v) >= Number(form.discount_value.value) || "Must be at least as much as the discount.",
    expires_at: (v) => v !== "" || "Choose an expiry date.",
};

// Which fields to check on which form (the form's data-validate attribute)
const formFields = {
    register: ["username", "email", "password", "confirm"],
    forgot_password: ["email"],
    reset_password: ["password", "confirm"],
    change_password: ["current_password", "password", "confirm"],
    delete_account: ["current_password"],
    login: [],
    checkout: ["full_name", "phone", "address"],
    contact: ["name", "email", "message"],
    product: ["name", "price", "sale_price", "stock"],
    coupon: ["code", "discount_value", "min_order", "expires_at"],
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

// password fields sit in a row with their Show button, so the message goes under the row
const errorAnchor = (input) => input.closest(".password-row") || input;

function showError(input, message) {
    clearError(input);
    input.classList.add("invalid");
    const span = document.createElement("span");
    span.className = "field-error";
    span.textContent = message;          // textContent, not innerHTML, so nothing is run as HTML
    errorAnchor(input).insertAdjacentElement("afterend", span);
}

function clearError(input) {
    input.classList.remove("invalid");
    const next = errorAnchor(input).nextElementSibling;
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
    // remove an error as soon as it is fixed, so the page does not jump when the button is clicked
    fields.forEach((input) => input.addEventListener("input", () => {
        if (input.classList.contains("invalid")) validateField(input, form);
    }));

    form.addEventListener("submit", (event) => {
        const allValid = fields.map((input) => validateField(input, form)).every(Boolean);
        if (!allValid) event.preventDefault();
    });
});

// ----- Password rules on every page where a new password is chosen: each rule is ticked as it is met -----
const passwordInput = document.getElementById("password");
const ruleItems = document.querySelectorAll("#password-rules li");
if (passwordInput && ruleItems.length) {
    const met = {
        length: (pw) => pw.length >= 8,
        upper: (pw) => /[A-Z]/.test(pw),
        lower: (pw) => /[a-z]/.test(pw),
        number: (pw) => /\d/.test(pw),
        symbol: (pw) => /[^A-Za-z0-9]/.test(pw),
    };
    passwordInput.addEventListener("input", () => {
        ruleItems.forEach((li) => li.classList.toggle("is-met", met[li.dataset.rule](passwordInput.value)));
    });
}

// ----- Show / hide password -----
document.querySelectorAll('input[type="password"]').forEach((input) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "show-password";
    button.textContent = "Show";
    button.setAttribute("aria-label", "Show password");
    button.addEventListener("click", () => {
        const show = input.type === "password";
        input.type = show ? "text" : "password";
        button.textContent = show ? "Hide" : "Show";
        button.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
    const row = document.createElement("div");
    row.className = "password-row";
    input.before(row);
    row.append(input, button);
});

// ----- Confirm before deleting or cancelling -----
// (No inline onclick="" because our Content Security Policy blocks inline scripts.)
// <dialog> closes on Escape by itself, which counts as "no".
const confirmDialog = document.getElementById("confirm-dialog");
document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        event.preventDefault();
        confirmDialog.querySelector("p").textContent = form.dataset.confirm;
        confirmDialog.returnValue = "no";
        confirmDialog.showModal();
        confirmDialog.onclose = () => {
            if (confirmDialog.returnValue === "yes") form.submit();   // submit() does not fire this listener again
        };
    });
});

// ----- Hide success / info messages after a few seconds -----
setTimeout(() => {
    document.querySelectorAll(".flash-success, .flash-info").forEach((el) => el.remove());
}, 5000);

// ----- Menu button on small screens -----
const menuToggle = document.querySelector(".menu-toggle");
const siteMenu = document.getElementById("site-menu");
if (menuToggle && siteMenu) {
    menuToggle.hidden = false;
    const setMenu = (open) => {
        siteMenu.classList.toggle("is-open", open);
        menuToggle.setAttribute("aria-expanded", String(open));
        menuToggle.textContent = open ? "Close" : "Menu";
    };
    menuToggle.addEventListener("click", () => setMenu(!siteMenu.classList.contains("is-open")));
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && siteMenu.classList.contains("is-open")) {
            setMenu(false);
            menuToggle.focus();
        }
    });
}

// ----- Sale countdown -----
// The server sends the seconds left, so a wrong clock on the visitor's computer does not matter.
// This is only a display: the server decides when sale prices stop.
const countdown = document.querySelector(".countdown");
if (countdown) {
    const endsAt = Date.now() + Number(countdown.dataset.secondsLeft) * 1000;
    const show = (part, value) => {
        countdown.querySelector(`[data-part="${part}"]`).textContent = String(value).padStart(2, "0");
    };
    const tick = () => {
        const left = Math.max(0, Math.round((endsAt - Date.now()) / 1000));
        show("days", Math.floor(left / 86400));
        show("hours", Math.floor(left / 3600) % 24);
        show("minutes", Math.floor(left / 60) % 60);
        show("seconds", left % 60);
        if (left === 0) {
            clearInterval(timer);
            setTimeout(() => location.reload(), 1500);   // load the page again with normal prices
        }
    };
    const timer = setInterval(tick, 1000);
}

// ----- Add to cart without reloading the page -----
const toast = document.getElementById("toast");
let toastTimer;
function showToast(message, isError = false) {
    toast.querySelector("p").textContent = message;
    toast.classList.toggle("is-error", isError);
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; }, 5000);
}

document.querySelectorAll("form[data-cart-add]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        try {
            const response = await fetch(form.action, {
                method: "POST",
                body: new FormData(form),
                headers: { Accept: "application/json" },
            });
            if (!response.ok) throw new Error(`Status ${response.status}`);
            document.dispatchEvent(new Event("session-renewed"));
            const { added, message, cart_count: count } = await response.json();
            document.getElementById("cart-count").textContent = count;
            if (added && document.querySelector("[data-cart-page]")) location.reload();
            showToast(message, !added);
        } catch (error) {
            form.submit();      // something went wrong: send the form the normal way instead
        } finally {
            button.disabled = false;
        }
    });
});

// ----- Forms that send themselves when a value changes (sorting, cart quantity) -----
document.querySelectorAll("form[data-auto-submit]").forEach((form) => {
    let timer;
    form.addEventListener("change", () => {
        clearTimeout(timer);
        timer = setTimeout(() => form.requestSubmit(), form.method === "post" ? 500 : 0);
    });
});

// ----- Minus and plus buttons around quantity boxes -----
document.querySelectorAll("input.qty").forEach((input) => {
    const box = document.createElement("div");
    box.className = "stepper";
    input.before(box);
    const step = (label, text, change) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = text;
        button.setAttribute("aria-label", label);
        button.addEventListener("click", () => {
            const next = Math.min(Number(input.max), Math.max(Number(input.min), Number(input.value) + change));
            if (next === Number(input.value)) return;
            input.value = next;
            input.dispatchEvent(new Event("change", { bubbles: true }));
        });
        return button;
    };
    box.append(step("One less", "\u2212", -1), input, step("One more", "+", 1));
});

// ----- Product suggestions under the search box -----
const searchForm = document.querySelector("form[data-suggest]");
if (searchForm) {
    const input = searchForm.querySelector("input");
    const list = searchForm.querySelector(".suggestions");
    let timer;
    const suggest = async () => {
        const text = input.value.trim();
        if (text.length < 2) { list.hidden = true; return; }
        try {
            const response = await fetch(`${searchForm.dataset.suggest}?q=${encodeURIComponent(text)}`);
            if (!response.ok) throw new Error(`Status ${response.status}`);
            const products = await response.json();
            if (input.value.trim() !== text) return;      // the visitor kept typing, this answer is old
            list.replaceChildren(...products.map(({ name, price, image, url }) => {
                const item = document.createElement("li");
                const link = document.createElement("a");
                link.href = url;
                const picture = document.createElement("img");
                picture.src = image;
                picture.alt = "";
                const label = document.createElement("span");
                label.textContent = name;
                const cost = document.createElement("b");
                cost.textContent = price;
                link.append(picture, label, cost);
                item.append(link);
                return item;
            }));
            list.hidden = products.length === 0;
        } catch (error) {
            list.hidden = true;       // the normal search still works with Enter
        }
    };
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(suggest, 200); });
    searchForm.addEventListener("keydown", (event) => { if (event.key === "Escape") list.hidden = true; });
    document.addEventListener("click", (event) => { if (!searchForm.contains(event.target)) list.hidden = true; });
    searchForm.addEventListener("focusout", (event) => {
        if (event.relatedTarget && !searchForm.contains(event.relatedTarget)) list.hidden = true;
    });
}

// ----- Session timeout warning -----
// The server ends the session after 30 minutes without opening a page. This only warns the user first.
const timeoutWarning = document.getElementById("timeout-warning");
if (timeoutWarning) {
    const title = timeoutWarning.querySelector(".timeout-title");
    const clock = timeoutWarning.querySelector(".timeout-clock");
    const stayForm = timeoutWarning.querySelector("form");
    const stayButton = stayForm.querySelector("button");
    const warnSeconds = Number(timeoutWarning.dataset.warnSeconds);

    // The end time is kept in localStorage because every open tab shares one session:
    // opening a page in one tab also moves the end time for the others.
    const saveEnd = (secondsLeft) => localStorage.setItem("sessionEndsAt", Date.now() + secondsLeft * 1000);
    const secondsLeft = () => Math.ceil((Number(localStorage.getItem("sessionEndsAt")) - Date.now()) / 1000);

    const goToLogin = () => {
        clearInterval(sessionTimer);
        const next = encodeURIComponent(location.pathname + location.search);
        location.href = `${timeoutWarning.dataset.loginUrl}?timeout=1&next=${next}`;
    };

    const checkSession = () => {
        const left = secondsLeft();
        if (left < 0) {                  // one second late, so the server has ended the session too
            goToLogin();
            return;
        }
        const warn = left <= warnSeconds;
        if (warn && timeoutWarning.hidden) title.textContent = "Are you still there?";
        if (!warn) title.textContent = "";
        timeoutWarning.hidden = !warn;
        clock.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
    };

    stayForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        stayButton.disabled = true;
        try {
            const response = await fetch(stayForm.action, { method: "POST", body: new FormData(stayForm) });
            if (response.ok) {
                const data = await response.json();
                saveEnd(data.seconds_left);
                // Put the new CSRF token in every form, so a page left open for hours still works
                document.querySelectorAll('input[name="csrf_token"]').forEach((input) => {
                    input.value = data.csrf_token;
                });
                checkSession();
            } else if (response.status === 401) {
                goToLogin();             // already logged out, for example in another tab
            } else {
                title.textContent = "That did not work. Please refresh the page.";
            }
        } catch (error) {
            title.textContent = "We could not reach the shop. Check your connection and try again.";
        }
        stayButton.disabled = false;
    });

    const restart = () => saveEnd(Number(timeoutWarning.dataset.secondsLeft));
    document.addEventListener("session-renewed", restart);      // adding to the cart also restarts the 30 minutes
    restart();
    const sessionTimer = setInterval(checkSession, 1000);
}
