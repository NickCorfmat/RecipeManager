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
@action.uses("index.html", auth, T)
def index():
    user = auth.get_user()
    message = T("Hello {first_name}").format(**user) if user else T("Hello")
    return dict(message=message)

# To create a recipe
@action("api/recipe", method="POST")
@action.uses(auth, db)
def put_recipe():

# To search a recipe
@action("api/recipe", method="GET")
@action.uses(db)
def get_recipe():

# For selecting a recipe
@action("api/recipe/<recipe_id:int>", method="GET")
@action.uses(db)
def get_recipe_detail(recipe_id):

# For updating a recipe, requires the user be the owner
@action("api/recipe/<recipe_id:int>", method="PUT")
@action.uses(auth, db)
def update_recipe(recipe_id):

# For deleting a recipe, requires ownership
@action("api/recipe/<recipe_id:int>", method="DELETE")
@action.uses(db)
def delete_recipe(recipe_id):

# For searching all recipe types
@action("api/recipe_type", method="GET")
@action.uses(db)
def get_recipe_type():

# To create a new ingredient
@action("api/ingredient", method="POST")
@action.uses(auth, db)
def put_ingredient():

# To search an ingredient
@action("api/ingredient", method="GET")
@action.uses(db)
def get_ingredient():

