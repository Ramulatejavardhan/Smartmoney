// Fill the shared delete-confirmation modal from the clicked button's data attributes.
(function () {
  var modal = document.getElementById("deleteModal");
  if (!modal) return;
  modal.addEventListener("show.bs.modal", function (event) {
    var trigger = event.relatedTarget;
    if (!trigger) return;
    document.getElementById("deleteForm").action = trigger.getAttribute("data-action");
    document.getElementById("deleteName").textContent = trigger.getAttribute("data-name");
  });
})();
