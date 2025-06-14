"use strict";

function clone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

let app = {};

app.empty_new_recipe = {
  name: "",
  type: "",
  description: "",
  servings: 0,
  instruction_steps: "",
  ingredients: [],
};

app.empty_new_ingredient = {
  name: "",
  unit: "",
  calories_per_unit: 0,
  description: "",
};

app.config = {
  data: function () {
    return {
      recipe: clone(app.empty_new_recipe),
      ingredient: clone(app.empty_new_ingredient),
      recipes: [],
      selected_recipes: [],
      selectedRecipe: null,
      newRecipe: {
        name: "",
        type: [],
        description: "",
        servings: 1,
        image_url: "",
        instructions: [{ description: "" }],
      },
      recipeIngredients: [],
      ingredients: [],
      selected_ingredients: [],
      selectedIngredientId: "",
      newIngredientName: "",
      units: [
        "grams",
        "kilograms",
        "liters",
        "milliliters",
        "cups",
        "tablespoons",
        "teaspoons",
        "pieces",
        "slices",
      ],
      recipe_types: [],
      selected_recipe_types: [],
      editing: { current: null },
      quantity: "",
      recipe_search_query: "",
      ingredient_search_query: "",
      currentUserId: null,
      showMyRecipesModal: false,
      error_message: "",
      showForm: false,
      showRecipeModal: false,
      currentUserEmail: null,
      isAuthenticated: false,
      isEditing: false,
      editingRecipeId: null,
    };
  },
  methods: {
    check_authentication: function () {
      const userElement = document.querySelector(
        "nav a.navbar-link.is-primary"
      );
      if (userElement && userElement.textContent.trim()) {
        this.currentUserEmail = userElement.textContent.trim();
        this.isAuthenticated = true;
        this.get_current_user();
      } else {
        this.isAuthenticated = false;
        this.currentUserEmail = null;
        this.currentUserId = null;
      }
    },
    handleAddRecipeClick() {
      if (!this.isAuthenticated) {
        alert("Please log in to add a recipe.");
        return;
      }
      this.showRecipeModal = true;
    },

    search_recipes: function () {
      const query = this.recipe_search_query.toLowerCase().trim();
      if (!query) {
        this.selected_recipes = [];
        return;
      }

      fetch(`/recipes/api/recipes?query=${encodeURIComponent(query)}`)
        .then((res) => res.json())
        .then((data) => {
          if (data.status === "ok") {
            this.selected_recipes = data.recipes;
          }
        });
    },
    create_recipe: function () {
      const options = {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(this.recipe),
      };

      fetch("/recipes/api/recipes", options)
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok") {
            this.recipes.unshift(data.recipe);
            this.recipe = clone(app.empty_new_recipe); // Reset recipe submission form
            this.showForm = false; // closes the form
            this.load_recipes(); // helps to refreshlist
          } else {
            this.error_message = data.errors;
            alert("Error: " + (data.errors || "Failed to create recipe"));
          }
        });
    },
   edit_recipe(recipe) {
      this.isEditing = true;
      this.editingRecipeId = recipe.id;
      this.showRecipeModal = true;

      this.newRecipe = {
        name: recipe.name,
        type: recipe.type,
        description: recipe.description,
        servings: recipe.servings,
        image_url: recipe.image, // fallback if missing
        instructions: recipe.instructions.map(s => ({ description: s.description || s })) || [{ description: "" }],
      };

      this.recipeIngredients = recipe.ingredients.map(ing => ({
        id: ing.id,
        name: ing.name,
        quantity: ing.quantity,
        unit: ing.unit,
      }));
    },

    update_recipe: function (recipe) {
      const options = {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          name: recipe.name,
          type: recipe.type,
          description: recipe.description,
          servings: recipe.servings,
          instruction_steps: recipe.instruction_steps,
          image_url: recipe.image_url,
        }),
      };

      fetch(`/recipes/api/recipes/${recipe.id}`, options)
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok" && !data.errors) {
            this.recipes = data.recipes;
            this.error_message = "";
            this.editing = { current: null };
          } else {
            this.error_message = data.errors;
          }
        });
    },
    cancel: function () {
      // cancel search
    },
    openRecipe(recipe) {
      fetch(`/recipes/api/recipes/${recipe.id}`)
        .then((res) => res.json())
        .then((data) => {
          if (data.status === "ok") {
            const r = data.recipe;

            // Split instructions into list of steps using any kind of newline
            r.instructions = r.instruction_steps
              .split(/\r?\n+/) // handles \n, \r\n, or \r
              .filter((step) => step.trim() !== "") // remove blank lines
              .map((step) => ({ description: step }));

            this.selectedRecipe = r;
          }
        });
    },
    closeRecipe: function () {
      this.selectedRecipe = null;
    },
    addStep() {
      this.newRecipe.instructions.push({ description: "" });
    },
    removeStep(index) {
      this.newRecipe.instructions.splice(index, 1);
    },
    addSelectedIngredient() {
      const ing = this.ingredients.find(
        (i) => i.id === parseInt(this.selectedIngredientId)
      );
      if (ing && !this.recipeIngredients.some((i) => i.id === ing.id)) {
        this.recipeIngredients.push({
          id: ing.id,
          name: ing.name,
          quantity: "",
          unit: "",
        });
        this.selectedIngredientId = "";
      }
    },

    addNewIngredient() {
      const name = this.newIngredientName.trim();
      if (!name) return;

      if (
        this.recipeIngredients.some(
          (i) => i.name.toLowerCase() === name.toLowerCase()
        )
      ) {
        this.error_message = "This ingredient is already added.";
        return;
      }

      // new ingredient
      const newIng = {
        name: name,
        unit: "g",
        calories_per_unit: 0,
        description: "",
      };

      // store it in the database
      fetch("/recipes/api/ingredient", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newIng),
      })
        .then((res) => res.json())
        .then((data) => {
          if (data.status === "ok") {
            const saved = data.ingredient;

            // add to dropdown list
            this.ingredients.push(saved);

            // add to display list
            this.recipeIngredients.push({
              id: saved.id,
              name: saved.name,
              quantity: "",
              unit: saved.unit,
            });

            this.newIngredientName = "";
          } else {
            this.error_message = data.errors || "Failed to create ingredient.";
          }
        });
    },

    removeIngredient(index) {
      this.recipeIngredients.splice(index, 1);
    },
    submitRecipe: function () {
      const steps = this.newRecipe.instructions
        .map(step => step.description.trim())
        .filter(desc => desc.length > 0)
        .join('\r\n');
      console.log("starting submit")

      const ingredients = this.recipeIngredients.map(i => ({
        ingredient_id: i.id,
        quantity: parseFloat(i.quantity),
        unit: i.unit
      }));

      const payload = {
        name: this.newRecipe.name.trim(),
        type: this.newRecipe.type,
        description: this.newRecipe.description.trim(),
        servings: this.newRecipe.servings,
        instruction_steps: steps,
        ingredients: ingredients,
        image_url: this.newRecipe.image_url || ""
      };

      if (!payload.name || !payload.description || ingredients.length === 0 || !steps) {
        this.error_message = "Please fill out all required fields.";
        return;
      }

      const method = this.isEditing ? "PUT" : "POST";
      const url = this.isEditing
        ? `/recipes/api/recipes/${this.editingRecipeId}`
        : "/recipes/api/recipes";
      console.log(url)
      console.log(method)

      fetch(url, {
        method: method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then((res) => res.json())
        .then((data) => {
          if (data.status === "ok") {
            this.load_recipes();
            this.resetRecipeForm();
          } else {
            this.error_message = data.errors || "Error saving recipe.";
          }
        });
    },
    delete_recipe: function (recipe) {
      fetch(`/recipes/api/recipes/${recipe.id}`, { method: "DELETE" })
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok" && !data.errors) {
            app.load_everything();
          }
        });
    },
    search_ingredients: function () {
      const query = this.ingredient_search_query.toLowerCase().trim();
      if (!query) {
        this.selected_recipes = [];
        return;
      }

      fetch(`/recipes/api/ingredient?query=${encodeURIComponent(query)}`)
        .then((res) => res.json())
        .then((data) => {
          if (data.status === "ok") {
            this.selected_ingredients = data.ingredients;
          }
        });
    },
    create_ingredient: function () {
      const options = {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(this.ingredient),
      };

      fetch("/recipes/api/ingredient", options)
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok") {
            this.ingredients.unshift(data.ingredient);
            this.ingredient = clone(app.empty_new_ingredient); // Reset ingredient submission form
          } else {
            this.error_message = data.errors;
          }
        });
    },
    update_recipe_ingredient: function (recipe) {
      const options = {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          ingredient: this.ingredient,
          quantity: this.quantity,
        }),
      };

      fetch(`/recipes/api/${recipe.id}/ingredient`, options)
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok") {
            this.ingredient = clone(app.empty_new_ingredient);
            this.quantity = "";
          } else {
            this.error_message = data.errors;
          }
        });
    },
    resetRecipeForm() {
      this.newRecipe = {
        name: "",
        type: [],
        description: "",
        servings: 1,
        image_url: "",
        instructions: [{ description: "" }],
      };
      this.recipeIngredients = [];
      this.isEditing = false;
      this.editingRecipeId = null;
      this.showRecipeModal = false;
    },
    load_everything: function () {
      // this will be used to run the inital gets on the homepage
      this.load_recipes();
      this.load_recipe_types();
      this.load_ingredients();
      this.get_current_user();
    },
    load_recipes: function () {
      fetch("/recipes/api/recipes")
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok") {
            this.recipes = data.recipes;
          }
        });
    },
    load_recipe_types: function () {
      fetch("/recipes/api/recipe_type")
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok") {
            this.recipe_types = data.recipe_types;
          }
        });
    },
    load_ingredients: function () {
      fetch("/recipes/api/ingredient_list")
        .then((res) => res.json())
        .then((data) => {
          if (data.status == "ok") {
            this.ingredients = data.ingredients;
          }
        });
    },
    get_current_user: function () {
      fetch("/recipes/api/user_info")
        .then(res => res.json())
        .then(data => {
          if (data.status === "ok") {
            this.currentUserId = data.id;
            console.log("Current user ID:", data.id); // ✅ for debugging
          }
        });
    },
  },
};
app.vue = Vue.createApp(app.config).mount("#app");
app.vue.load_everything();
app.vue.check_authentication();
app.vue.get_current_user();

// to handle our mutliple instructions steps, insert the, as an array then do
// instruction_steps = "\n::\n".join(data["instruction_steps"])
// this will allow us to keep the steps in one string seperated by "\n::\n"
// then when we have to retrieve some steps we can use this line
// steps = recipe.instruction_steps.split("\n::\n")
// which will allow us to split it back into an array format for displaying
