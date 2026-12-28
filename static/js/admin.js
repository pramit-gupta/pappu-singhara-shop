document.addEventListener("DOMContentLoaded", () => {
    // Mobile sidebar toggle
    const menuToggle = document.getElementById("adminMenuToggle");
    const sidebar = document.getElementById("adminSidebar");
    if (menuToggle && sidebar) {
        menuToggle.addEventListener("click", () => {
            sidebar.classList.toggle("open");
        });
    }

    // Add Food Modal
    const openAddBtn = document.getElementById("openAddFoodModal");
    const addModal = document.getElementById("addFoodModal");
    if (openAddBtn && addModal) {
        openAddBtn.addEventListener("click", () => addModal.classList.add("open"));
    }

    // Edit Food Modal
    const editModal = document.getElementById("editFoodModal");
    const editForm = document.getElementById("editFoodForm");
    document.querySelectorAll(".edit-food-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            if (!editModal || !editForm) return;
            const id = btn.dataset.id;
            editForm.action = `/admin/foods/${id}/edit`;
            document.getElementById("editFoodCategory").value = btn.dataset.category;
            document.getElementById("editFoodName").value = btn.dataset.name;
            document.getElementById("editFoodNameHi").value = btn.dataset.nameHi || "";
            document.getElementById("editFoodPrice").value = btn.dataset.price;
            document.getElementById("editFoodDescription").value = btn.dataset.description || "";
            document.getElementById("editFoodAvailable").checked = btn.dataset.available === "1";
            editModal.classList.add("open");
        });
    });

    // Close modals
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const modal = document.getElementById(btn.dataset.closeModal);
            if (modal) modal.classList.remove("open");
        });
    });

    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
        backdrop.addEventListener("click", (e) => {
            if (e.target === backdrop) {
                backdrop.classList.remove("open");
            }
        });
    });
});
