from pydal.validators import *
from .common import Field, db, auth

db.define_table(
    "ingredient",
    Field("name", "text", unique=True, requires=IS_NOT_EMPTY()),
    Field("unit", "text", requires=IS_NOT_EMPTY()), # types like grams, ml, et...
    Field("calories_per_unit", "float", default=0),
    Field("description", "text"),
)

db.define_table(
    "recipe",
    Field("name", "text", requires=IS_NOT_EMPTY()),
    Field("type", "text", requires=IS_NOT_EMPTY()),
    Field("description", "text"),
    Field("image", "upload", requires=IS_EMPTY_OR(IS_IMAGE(extensions=["jpeg","png"])), minsize=(800,800), maxsize=(1600,1600)),
    Field("servings", "integer", default=1, requires=IS_INT_IN_RANGE(1,None)),
    Field("instruction_steps", "text", requires=IS_NOT_EMPTY()),
    Field("calories", "float", default=0),
    Field("author", "reference auth_user", default=lambda: auth.user_id, readable=False, writable=False, requires=IS_NOT_EMPTY()),
    auth.signature,
)

db.define_table(
    "recipe_ingredient",
    Field("recipe_id", "reference recipe", requires=IS_NOT_EMPTY()),
    Field("ingredient_id", "reference ingredient", requires=IS_NOT_EMPTY()),
    Field("quantity_per_serving", "string", default="Go with your Gut"),
)

db.commit()
