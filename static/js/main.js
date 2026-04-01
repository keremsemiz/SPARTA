console.log("Script loaded successfully");

document.addEventListener("DOMContentLoaded", function () {
  const modal = document.getElementById("edit-project-modal");
  const createBtn = document.getElementById("new-project-btn");
  const closeBtn = document.getElementById("close-edit-modal");
  const cancelBtn = document.getElementById("cancel-edit-btn");
  const form = document.getElementById("edit-project-form");
  const projectName = document.getElementById("project-name");
  const projectDesc = document.getElementById("project-desc");
  const projectId = document.getElementById("project-id");

  if (createBtn) {
    createBtn.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();

      if (form) {
        form.reset();
        projectId.value = "";
        modal.style.display = "block";
      }
    });
  }

  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      modal.style.display = "none";
    });
  }

  if (cancelBtn) {
    cancelBtn.addEventListener("click", function () {
      modal.style.display = "none";
    });
  }

  window.addEventListener("click", function (event) {
    if (event.target === modal) {
      modal.style.display = "none";
    }
  });

  if (form) {
    let isSubmitting = false;

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      e.stopPropagation();

      if (isSubmitting) {
        console.log("Form submission already in progress");
        return false;
      }

      isSubmitting = true;

      const requestId =
        Date.now().toString() + Math.random().toString().slice(2, 7);

      const data = {
        name: projectName.value,
        description: projectDesc.value,
      };

      const url = projectId.value
        ? `/api/projects/${projectId.value}`
        : "/api/projects";
      const method = projectId.value ? "PUT" : "POST";

      fetch(url, {
        method: method,
        headers: {
          "Content-Type": "application/json",
          "X-Request-ID": requestId,
        },
        body: JSON.stringify(data),
        cache: "no-cache",
        credentials: "same-origin",
      })
        .then((response) => {
          if (!response.ok) {
            throw new Error("Network response was not ok");
          }
          return response.json();
        })
        .then((data) => {
          modal.style.display = "none";

          window.location.href = "/projects";
        })
        .catch((error) => {
          console.error("Error:", error);
          alert("There was a problem saving your project");
          isSubmitting = false;
        })
        .finally(() => {
          isSubmitting = false;
        });

      return false;
    });
  }

  const editButtons = document.querySelectorAll(".edit-project");
  editButtons.forEach((button) => {
    button.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();

      const id = this.getAttribute("data-id");
      if (!id) return;

      fetch(`/api/projects/${id}`)
        .then((response) => {
          if (!response.ok) {
            throw new Error("Network response was not ok");
          }
          return response.json();
        })
        .then((data) => {
          projectId.value = data.id;
          projectName.value = data.name;
          projectDesc.value = data.description || "";
          modal.style.display = "block";
        })
        .catch((error) => {
          console.error("Error:", error);
          alert("Could not load project data");
        });
    });
  });

  const deleteButtons = document.querySelectorAll(".delete-project");
  deleteButtons.forEach((button) => {
    button.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();

      if (
        confirm(
          "Are you sure you want to delete this project? This action cannot be undone."
        )
      ) {
        const id = this.getAttribute("data-id");
        if (!id) return;

        fetch(`/api/projects/${id}`, {
          method: "DELETE",
        })
          .then((response) => {
            if (!response.ok) {
              throw new Error("Network response was not ok");
            }
            const projectCard = this.closest(".project-card");
            if (projectCard) {
              projectCard.remove();

              const projectCards = document.querySelectorAll(".project-card");
              if (projectCards.length === 0) {
                const projectsGrid = document.querySelector(".projects-grid");
                if (projectsGrid) {
                  const emptyState = document.createElement("div");
                  emptyState.className = "empty-state";
                  emptyState.innerHTML =
                    "<p>You don't have any projects yet. Create your first project to get started!</p>";
                  projectsGrid.parentNode.replaceChild(
                    emptyState,
                    projectsGrid
                  );
                }
              }
            } else {
              window.location.href = "/projects";
            }
          })
          .catch((error) => {
            console.error("Error:", error);
            alert("There was a problem deleting the project");
          });
      }
    });
  });

  const loadAnalysisButtons = document.querySelectorAll(".load-analysis-btn");
  if (loadAnalysisButtons.length > 0) {
    loadAnalysisButtons.forEach((button) => {
      button.addEventListener("click", function (e) {
        console.log("Loading analysis:", this.getAttribute("href"));
      });
    });
  }
});

document.addEventListener("DOMContentLoaded", function () {
  const plotButtonMap = {
    "save-s-parameter": "s_parameter",
    "save-impedance": "impedance",
    "save-group-delay": "group_delay",
    "save-tx-parameter": "tx_parameter",
    "save-tx-s21": "tx_s21",
    "save-tx-s11-s22": "tx_s11_s22",
    "save-tx-group-delay": "tx_group_delay",
    "save-comparison-s": "comparison_s",
    "save-comparison-impedance": "comparison_impedance",
  };

  document.addEventListener("click", function (event) {
    const button = event.target.closest(".save-plot-btn");
    if (button) {
      const plotType =
        button.getAttribute("data-type") || button.id.replace("save-", "");
      event.preventDefault();
      savePlot(plotType);
    }
  });

  document.querySelectorAll('[id^="save-mode-"]').forEach((button) => {
    if (!button.classList.contains("save-plot-btn")) {
      button.addEventListener("click", function () {
        const modeIdx = button.id.split("-")[2];
        savePlot(`mode_${modeIdx}`);
      });
    }
  });

  document.querySelectorAll('[id^="save-tx-mode-"]').forEach((button) => {
    if (!button.classList.contains("save-plot-btn")) {
      button.addEventListener("click", function () {
        const modeIdx = button.id.split("-")[3];
        savePlot(`tx_mode_${modeIdx}`);
      });
    }
  });

  function savePlot(plotType) {
    console.log("Save plot function called for:", plotType);

    const format = prompt("Select format (png, jpg, svg, pdf):", "png");
    if (!format) return;

    fetch("/api/save_plot", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        plot_type: plotType,
        format: format,
      }),
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error(
            `Server responded with ${response.status}: ${response.statusText}`
          );
        }
        return response.json();
      })
      .then((data) => {
        console.log("Server response:", data);
        if (data.success) {
          const link = document.createElement("a");
          link.href = data.file_url;
          link.download = data.filename;

          document.body.appendChild(link);
          link.click();
          document.body.removeChild(link);
        } else {
          alert("Error saving plot: " + data.error);
        }
      })
      .catch((error) => {
        console.error("Error:", error);
        alert("Error saving plot. See console for details.");
      });
  }

  console.log(
    "Save plot buttons found:",
    document.querySelectorAll(".save-plot-btn").length
  );
  console.log(
    "Mode save buttons found:",
    document.querySelectorAll('[id^="save-mode-"]').length
  );
  console.log(
    "TX mode save buttons found:",
    document.querySelectorAll('[id^="save-tx-mode-"]').length
  );
});

document.addEventListener("click", function (e) {
  console.log("Element clicked:", e.target);

  if (e.target.tagName === "BUTTON") {
    console.log("Button clicked:", e.target.id, e.target.className);
  }

  if (
    e.target.classList.contains("save-plot-btn") ||
    e.target.closest(".save-plot-btn")
  ) {
    console.log("Save plot button detected!");
  }
});
document.addEventListener("DOMContentLoaded", function() {
  document.querySelectorAll('.date-format').forEach(element => {
    const isoDate = element.getAttribute('data-date');
    if (isoDate) {
      try {
        const date = new Date(isoDate);
        if (!isNaN(date)) {
          const hours = String(date.getHours()).padStart(2, '0');
          const minutes = String(date.getMinutes()).padStart(2, '0');
          const day = String(date.getDate()).padStart(2, '0');
          const month = String(date.getMonth() + 1).padStart(2, '0');
          const year = date.getFullYear();
          
          element.textContent = `${hours}:${minutes}, ${day}.${month}.${year}`;
        }
      } catch (e) {
        console.error("Error formatting date:", e);
      }
    }
  });
});