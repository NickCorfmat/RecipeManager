"""
This file defines actions, i.e. functions the URLs are mapped into
The @action(path) decorator exposed the function at URL:

    http://127.0.0.1:8000/{app_name}/{path}

If app_name == '_default' then simply

    http://127.0.0.1:8000/{path}

If path == 'index' it can be omitted:

    http://127.0.0.1:8000/

The path follows the bottlepy syntax.

@action.uses('generic.html')  indicates that the action uses the generic.html template
@action.uses(session)         indicates that the action uses the session
@action.uses(db)              indicates that the action uses the db
@action.uses(T)               indicates that the action uses the i18n & pluralization
@action.uses(auth.user)       indicates that the action requires a logged in user
@action.uses(auth)            indicates that the action requires the auth object

session, db, T, auth, and tempates are examples of Fixtures.
Warning: Fixtures MUST be declared with @action.uses({fixtures}) else your app will result in undefined behavior
"""

from yatl.helpers import A

from py4web import URL, abort, action, redirect, request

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


@action("index")
@action.uses("index.html")
def index():
    redirect(URL("static", "index.html"))

# To create a recipe
@action("api/recipe", method="POST")
@action.uses(auth, db)
def create_recipe():
    user = auth.get_user()
    if not user:
        return dict(errors="Not logged in")

    # Checks each field for any requirement errors
    data = request.json
    required_fields = ["name", "type_id", "description", "servings", "instruction_steps", "ingredients"]
    missing = [field for field in required_fields if data.get(field) is None]
    if missing:
        return dict(errors=f"Missing fields: {', '.join(missing)}")
    
    recipe_result = db.recipe.validate_and_insert(
        name=data["name"],
        type_id=data["type_id"],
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
    return dict(status="ok", id=recipe_id)

# To search a recipe
@action("api/recipe", method="GET")
@action.uses(db)
def get_recipe():
    # get recipe name and type_id from query
    name = request.query.get("name")
    type_id = request.query.get("type_id")

    # filter recipes by name and type
    query = db.recipe.id > 0
    if name:
        query &= db.recipe.name.contains(name)
    
    # ensure type_id is of valid type
    if type_id and type_id.isdigit():
        query &= db.recipe.type_id==int(type_id)

    recipes = [row.as_dict() for row in db(query).select()]
    return dict(status="ok", recipes=recipes)

# For selecting a recipe
@action("api/recipe/<recipe_id:int>", method="GET")
@action.uses(db)
def get_recipe_detail(recipe_id):
    recipe = db.recipe[recipe_id]
    if not recipe:
        return dict(errors="Recipe not found")

    return recipe.as_dict()

# For updating a recipe, requires the user be the owner
@action("api/recipe/<recipe_id:int>", method="PUT")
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
    fields = ["name", "type_id", "description", "servings", "instruction_steps"]
    valid_data = {key: data[key] for key in fields if key in data}
    
    recipe.update_record(**valid_data)

    return dict(status="ok", id=recipe_id)

# For deleting a recipe, requires ownership
@action("api/recipe/<recipe_id:int>", method="DELETE")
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
def get_recipe_type():
    # query all rows in recipe_type db
    rows = db(db.recipe_type).select()
    recipe_types = [row.as_dict() for row in rows]

    return dict(status="ok", recipe_types=recipe_types)

# To create a new ingredient
@action("api/ingredient", method="POST")
@action.uses(auth, db)
def put_ingredient():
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
        
    return dict(status="ok", id=ingredient_id)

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

