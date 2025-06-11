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
    return dict(user=user)

# To create a recipe
@action("api/recipes", method="POST")
@action.uses(auth, db)
def create_recipe():
    user = auth.get_user()
    if not user:
        return dict(errors="Not logged in")
    print("User ID is", user["id"])
    print("About to insert recipe with author ID:", user["id"])

    # Checks each field for any requirement errors
    data = request.json
    required_fields = ["name", "type", "description", "servings", "instruction_steps", "ingredients"]
    missing = [field for field in required_fields if data.get(field) is None]
    if missing:
        return dict(errors=f"Missing fields: {', '.join(missing)}")
    
    recipe_result = db.recipe.validate_and_insert(
        name=data["name"],
        type=data["type"],
        description=data["description"],
        servings=data["servings"],
        instruction_steps=data["instruction_steps"],
        author=user["id"]
    )

    # Checks for validate and insert errors when pushing
    recipe_id = recipe_result.get("id")
    if not recipe_id:
        return recipe_result

    # for creating the link between ingredients and recipe
    for ing in data["ingredients"]:
        db.recipe_ingredient.insert(
            recipe_id=recipe_id,
            ingredient_id=ing["ingredient_id"],
            quantity_per_serving=ing["quantity"]
        )
    
    recipe = db.recipe[recipe_id]
    return dict(status="ok", recipe=recipe.as_dict())

# To search a recipe
@action("api/recipes", method="GET")
@action.uses(db)
def get_recipe():
    # get recipe name and type from query
    recipe_name = request.query.get("name")
    recipe_type = request.query.get("type")

    # filter recipes by name and type
    query = db.recipe.id > 0
    if recipe_name:
        query &= db.recipe.name.contains(recipe_name)
    if recipe_type:
        query &= db.recipe.type.contains(recipe_type)

    recipes = [row.as_dict() for row in db(query).select()]
    return dict(status="ok", recipes=recipes)

# For selecting a recipe
@action("api/recipes/<recipe_id:int>", method="GET")
@action.uses(db)
def get_recipe_detail(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(errors="Recipe not found")

    return recipe.as_dict()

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
    fields = ["name", "type", "description", "servings", "instruction_steps"]
    valid_data = {key: data[key] for key in fields if key in data}
    
    recipe.update_record(**valid_data)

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

    # retrieve ingredient from json
    data = request.json.get("ingredient")
    if not data:
        return dict(errors="Error retrieving ingredient")

    # retrieve ingredient from database
    ingredient_id = data.get("id")
    ingredient = db.ingredient(ingredient_id)

    # create new ingredient entry if not already in database
    if not ingredient:
        ingredient_result = db.ingredient.validate_and_insert(
            name=data["name"],
            unit=data["unit"],
            calories_per_unit=data["calories_per_unit"],
            description=data["description"],
        )

        # Checks for validate and insert errors when pushing
        ingredient_id = ingredient_result.get("id")
        if not ingredient_id:
            return dict(errors="Error creating new ingredient")

        ingredient = db.ingredient[ingredient_id]
    
    # clear link between ingredient and its respective recipe
    db((db.recipe_ingredient.recipe_id==recipe_id) &
        (db.recipe_ingredient.ingredient_id==ingredient_id)).delete()

    # create new recipe-ingredient link
    db.recipe_ingredient.validate_and_insert(
        recipe_id=recipe_id,
        ingredient_id=ingredient_id,
        quantity_per_serving=data["quantity"]
    )

    return dict(status="ok")

# To upload a recipe image
@action("api/recipes/<recipe_id:int>/new_image", method="POST")
@action.uses(auth.user, db)
def upload_recipe_image(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(errors="Recipe not found")

    # check for recipe ownership
    user_id = auth.current_user.get("id")
    if user_id != recipe.author:
        return dict(errors="Cannot edit other users' recipes")

    uploaded_image = request.files.get("image")
    if not uploaded_image:
        return dict(errors="Image not found")

    image_path = uploaded_image[len("recipe.image")]

    recipe.update_record(image=image_path)
    return dict(status="ok", image=image_path)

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
    rows = db(db.recipe).select(db.recipe.type.distinct())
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
    # Get ingredient name from query
    name = request.query.get("name")
    if not name:
        return dict(errors="Query 'name' missing")

    # retrieve ingredient from db
    ingredient = db(db.ingredient.name==name).select().first()
    if not ingredient:
        return dict(errors="Ingredient not found")

    return dict(status="ok", ingredient=ingredient.as_dict())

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

##################################################################
### Our Script For Filling our DB
##################################################################

def get_or_create_ingredient(name, calories, unit):
    row = db(db.ingredient.name ==name).select().first()
    if row:
        return row.id
    resp = db.ingredient.validate_and_insert(name=name, calories_per_unit=calories, unit=unit)
    if resp["errors"] != {}:
        print(f"Error on insert recipe_ingredient: {resp["errors"]}")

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
        instructions=meal.get("strInstructions","")[:512]
        image_url=meal.get("strMealThumb", "")
        tags=meal.get("strTags", "")
        location=meal.get("strArea","")
        description=(location+","+tags) if tags else location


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
                    recipe_id=recipe_id.get("id"),
                    ingredient_id=ing_id,
                    quantity_per_serving=(str(quantity) if quantity else "1")
                )
                total_calories += ing_calories * quantity
                if resp["errors"] != {}:
                    return dict(Error=f"Error on insert recipe_ingredient: {resp['errors']}")

        db(db.recipe.id == recipe_id).update(total_calories=total_calories)
        db.commit()
    return dict(success=f"Success on {n} iterations")