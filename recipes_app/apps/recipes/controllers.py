from yatl.helpers import A

from py4web import URL, abort, action, redirect, request
import requests

import re
from fractions import Fraction

from .common import (
    T,
    auth,
    authenticated,
    cache,
    db,
    flash,
    logger,
    session,
    unauthenticated,
)

#because this page should render dynamically we need to return from template index.html not from static/index.html 
@action("index")
@action.uses("index.html", auth)
def index():
    user = auth.get_user()
    return dict(
        user=user, 
        download_url=URL('download')
    )

# create a recipe
@action("api/recipes", method="POST")
@action.uses(auth.user, db)
def create_recipe():
    user = auth.get_user()
    if not user:
        return dict(status="error", errors="Not logged in")
    # Checks each field for any requirement errors
    data = request.json
    # changed field checking so its more flexible
    required_fields = ["name", "type", "description", "servings", "instruction_steps"]
    missing = [field for field in required_fields if not data.get(field)]
    if missing:
        return dict(status="error", errors=f"Missing fields: {', '.join(missing)}")    
    # Handle image field (frontend sends image_ur)
    image_url = data.get("image_url", "")

    recipe_type = data["type"]
    if isinstance(recipe_type, list):
        recipe_type = ", ".join(recipe_type)

    # Insert recipe
    recipe_id = db.recipe.insert(
        name=data["name"],
        type=recipe_type,
        description=data["description"],
        servings=data.get("servings", 1),
        instruction_steps=data["instruction_steps"],
        image=image_url,
        author=user["id"]
    )
    
    # Handle ingredients (if provided)
    if "ingredients" in data and data["ingredients"]:
        for ingredient in data["ingredients"]:
            # Add ingredient to recipe_ingredient table
            # You'll need to implement this part based on your schema
            pass
    
    # Returns created recipe
    recipe = db.recipe[recipe_id]
    return dict(status="ok", recipe=recipe.as_dict())


# To search a recipe
@action("api/recipes", method="GET")
@action.uses(db)
def get_recipe():
    query_str = request.query.get("query", "").lower().strip()

    # Match against recipe name, type, or ingredient name
    recipe_query = (db.recipe.name.contains(query_str)) | (db.recipe.type.contains(query_str))

    # Subquery: recipes that include ingredients matching the query
    ingredient_matches = db((db.ingredient.name.contains(query_str)) &
                            (db.recipe_ingredient.ingredient_id == db.ingredient.id)).select(
        db.recipe_ingredient.recipe_id)

    matching_recipe_ids = set(row.recipe_id for row in ingredient_matches)

    if matching_recipe_ids:
        recipe_query |= db.recipe.id.belongs(matching_recipe_ids)

    recipes = [row.as_dict() for row in db(recipe_query).select()]

    return dict(status="ok", recipes=recipes)


# For selecting a recipe
@action("api/recipes/<recipe_id:int>", method="GET")
@action.uses(db)
def get_recipe_detail(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(errors="Recipe not found")

    # Fetch ingredients linked to this recipe
    links = db(db.recipe_ingredient.recipe_id == recipe_id).select()
    ingredients = []
    for link in links:
        ing = db.ingredient[link.ingredient_id]
        if ing:
            ingredients.append({
                "name": ing.name,
                "unit": ing.unit,
                "quantity": link.quantity_per_serving,
            })

    recipe_dict = recipe.as_dict()
    recipe_dict["ingredients"] = ingredients
    recipe_dict["author_id"] = recipe.author

    return dict(status="ok", recipe=recipe_dict)

# For updating a recipe, requires the user be the owner
@action("api/recipes/<recipe_id:int>", method="PUT")
@action.uses(auth.user, db)
def update_recipe(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(errors="Recipe not found")

    # check for recipe ownership
    user_id = auth.current_user.get("id")
    if user_id != recipe.author:
        return dict(errors="Cannot edit other users' recipes")

    # update only valid recipe fields
    data = request.json
    fields = ["name", "type", "description", "servings", "instruction_steps", "image"]
    valid_data = {key: data[key] for key in fields if key in data}
    if "type" in valid_data and isinstance(valid_data["type"], list):
        valid_data["type"] = ", ".join(valid_data["type"])
    # handle type array
    recipe.update_record(**valid_data)
    update_total_calories(recipe_id)

    return dict(status="ok", id=recipe_id)

# For updating link between recipe and ingredient
@action("api/recipes/<recipe_id:int>/ingredient", method="PUT")
@action.uses(auth.user, db)
def update_recipe_ingredient(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(errors="Recipe not found")

    # check for recipe ownership
    user_id = auth.current_user.get("id")
    if user_id != recipe.author:
        return dict(errors="Cannot edit other users' recipes")

    # retrieve ingredient data from json
    ingredient_data = request.json.get("ingredient")
    if not ingredient_data:
        return dict(errors="Error retrieving ingredient")

    ingredient = db.ingredient(name=ingredient_data.get("name"))
    if not ingredient:
        return dict(errors="Ingredient not found")

    # retrieve quantity per serving data from json
    quantity_data = request.json.get("quantity")
    if not quantity_data:
        return dict(errors="Error retrieving quantity per serving")

    # clear link between ingredient and its respective recipe
    db((db.recipe_ingredient.recipe_id==recipe_id) &
        (db.recipe_ingredient.ingredient_id==ingredient.id)).delete()

    # create new recipe-ingredient link
    db.recipe_ingredient.validate_and_insert(
        recipe_id=recipe_id,
        ingredient_id=ingredient.id,
        quantity_per_serving=quantity_data
    )

    return dict(status="ok")

# For deleting a recipe, requires ownership
@action("api/recipes/<recipe_id:int>", method="DELETE")
@action.uses(auth.user, db)
def delete_recipe(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(errors="Recipe not found")

    # check for recipe ownership
    user_id = auth.current_user.get("id")
    if user_id != recipe.author:
        return dict(errors="Cannot delete other users' recipes")

    # delete all recipe references
    query = db.recipe_ingredient.id > 0
    query &= db.recipe_ingredient.recipe_id == recipe_id
    db(query).delete()

    # delete recipe
    db(db.recipe.id==recipe_id).delete()

    return dict(status="ok", id=recipe_id)

# For searching all recipe types
@action("api/recipe_type", method="GET")
@action.uses(db)
def get_recipe_types():
    # retrieve all recipe types (no duplicates)
    rows = db(db.recipe).select(db.recipe.type, distinct=True)
    recipe_types = [row.type for row in rows]

    return dict(status="ok", recipe_types=recipe_types)

# To create a new ingredient
@action("api/ingredient", method="POST")
@action.uses(auth, db)
def create_ingredient():
    user = auth.get_user()
    if not user:
        return dict(errors="Not logged in")

    # Checks each field for any requirement errors
    data = request.json
    required_fields = ["name", "unit", "calories_per_unit", "description"]
    missing = [field for field in required_fields if data.get(field) is None]
    if missing:
        return dict(errors=f"Missing fields: {', '.join(missing)}")
    
    ingredient_result = db.ingredient.validate_and_insert(
        name=data["name"],
        unit=data["unit"],
        calories_per_unit=data["calories_per_unit"],
        description=data["description"],
    )

    # Checks for validate and insert errors when pushing
    ingredient_id = ingredient_result.get("id")
    if not ingredient_id:
        return ingredient_result
    
    ingredient = db.ingredient[ingredient_id]
    return dict(status="ok", ingredient=ingredient.as_dict())

# To search an ingredient
@action("api/ingredient", method="GET")
@action.uses(db)
def get_ingredient():
    strSearch = request.query.get("query", "")

    # filter ingredients by name
    query = db.ingredient.name.contains(strSearch)
    ingredients = [row.as_dict() for row in db(query).select()]

    return dict(status="ok", ingredients=ingredients)

# Block API calls to update ingredient
@action("api/ingredient/<ingredient_id:int>", method="PUT")
@action.uses(db)
def update_ingredient(ingredient_id):
    return dict(errors="Cannot update ingredient once created")

# Block API calls to delete ingredient
@action("api/ingredient/<ingredient_id:int>", method="DELETE")
@action.uses(db)
def delete_ingredient(ingredient_id):
    return dict(errors="Cannot delete ingredient once created")

#for testing rn
@action("api/ingredient_list", method="GET")
@action.uses(db)
def ingredient_list():
    rows = db(db.ingredient).select()
    return dict(status="ok", ingredients=[r.as_dict() for r in rows])

# Used to get user id for displaying recipes
@action("api/user_info") 
@action.uses(auth.user)
def user_info():
    user = auth.get_user()
    return dict(status="ok", id=user["id"], email=user["email"])

def update_total_calories(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(error="Recipe not found.")

    ingredients = db(db.recipe_ingredient.recipe_id == recipe_id).select()
    total = 0.0

    for entry in ingredients:
        ing = db.ingredient[entry.ingredient_id]
        if ing:
            try:
                quantity = float(entry.quantity_per_serving)
            except ValueError:
                quantity = 1  # fallback if somehow stored as non-numeric

            total += quantity * (ing.calories_per_unit or 0)

    db(db.recipe.id == recipe_id).update(calories=round(total, 2))
    return dict(status="ok", updated_calories=round(total, 2))

##################################################################
### Our Script For Filling our DB
##################################################################

def get_or_create_ingredient(name, calories, unit):
    row = db(db.ingredient.name ==name).select().first()
    if row:
        return row.id
    resp = db.ingredient.validate_and_insert(name=name, calories_per_unit=calories, unit=unit)
    if resp["errors"] != {}:
        print(f"Error on insert recipe_ingredient: {resp['errors']}")

    return resp["id"]

def get_quantity_unit(qps):
    if not qps:
        return 1.0, "whole"
    qps = qps.strip()

    # Match a fraction or a decimal or integer at the start
    match = re.match(r"^(\d+\s\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)\s*(.*)", qps)
    
    if match:
        quantity_str, unit = match.groups()
        
        # Handle mixed fractions like "1 1/2"
        if ' ' in quantity_str:
            whole, frac = quantity_str.split()
            quantity = float(whole) + float(Fraction(frac))
        elif '/' in quantity_str:
            quantity = float(Fraction(quantity_str))
        else:
            quantity = float(quantity_str)
    else:
        quantity = 1.0
        unit = qps

    unit = unit.strip() if unit != "" else "whole"
    return quantity, unit

def parse_instructions(raw_instructions):
    normalized = re.sub(r"(\r\n|\r|\n)+", "\r\n", raw_instructions.strip())
    cleaned_lines = []
    for line in normalized.split("\r\n"):
        if not re.match(r"^\s*\d+[\.\)]", line.strip()):
            if len(line.strip()) > 3:
                cleaned_lines.append(line.strip())

    instructions = "\r\n".join(cleaned_lines)
    return instructions


@action("api/import_meals/<n:int>")
@action.uses(auth.user, db)
def import_meals(n):
    user = auth.get_user()
    if not user:
        return dict(error="You must be logged in to import meals.")

    for i in range(n):
        res = requests.get("https://www.themealdb.com/api/json/v1/1/random.php")
        meal = res.json()["meals"][0]

        name=meal["strMeal"]
        category=meal.get("strCategory", "Misc").strip()
        instructions=parse_instructions(meal.get("strInstructions",""))
        image_url=meal.get("strMealThumb", "")
        tags=meal.get("strTags", "")
        location=meal.get("strArea","")
        description=(location+","+tags) if tags else location
        descriptionTemp = description.split(",")
        description = ', '.join(descriptionTemp)


        if db(db.recipe.name == name).select().first():
            continue

        recipe_id = db.recipe.insert(
            name=name,
            type=category,
            description=description,
            image = image_url,
            servings=1,
            instruction_steps=instructions,
            author=user["id"]
        )
        if recipe_id["errors"] != None:
            return dict(Error=f"Error on insert recipe: {recipe_id['errors']}")

        total_calories=0
        # Loops through creating or linking an ingredient to the meal
        for j in range(1, 21):
            ing_name = meal.get(f"strIngredient{j}")
            qps = meal.get(f"strMeasure{j}")
            quantity, unit = get_quantity_unit(qps)
            if ing_name and ing_name.strip():
                ing_calories = len(ing_name)
                ing_id = get_or_create_ingredient(ing_name.strip(), ing_calories, unit)
                resp = db.recipe_ingredient.validate_and_insert(
                    recipe_id=recipe_id,
                    ingredient_id=ing_id,
                    quantity_per_serving=(str(quantity) if quantity else "1")
                )
                total_calories += ing_calories * quantity
                if resp["errors"] != {}:
                    return dict(Error=f"Error on insert recipe_ingredient: {resp['errors']}")
        db(db.recipe.id == recipe_id).update(calories=total_calories)
        db.commit()
    return dict(success=f"Success on {n} iterations")