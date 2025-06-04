"""
This file defines the database models
"""

from pydal.validators import *
from .common import Field, db, auth

### Define your table below
#
# db.define_table('thing', Field('name'))
#
## always commit your models to avoid problems later
#
# db.commit()
#

db.define_table(
    "ingredient",
    Field("name", "text", unique=True, requires=IS_NOT_EMPTY()),
    Field("unit", "text", requires=IS_NOT_EMPTY()), # types like grams, ml, et...
    Field("calories_per_unit", "float", default=0),
    Field("description", "text"),
)

db.define_table(
    "recipe_type",
    Field("name", "string", unique=True, requires=IS_NOT_EMPTY()), # types like maybe breakfast, main dish, dessert, soup
    Field("description", "text"),
)

db.define_table(
    "recipe",
    Field("name", "text", requires=IS_NOT_EMPTY()),
    Field("type_id", "reference recipe_type", requires=IS_NOT_EMPTY()),
    Field("description", "text"),
    Field("image", "upload"),
    Field("servings", "integer", default=1, requires=IS_INT_IN_RANGE(1,None)),
    Field("instruction_steps", "text", requires=IS_NOT_EMPTY()),
    Field("author", "reference auth_user", default=lambda: auth.user_id, readable=False, writable=False),
    auth.signature,
)

db.define_table(
    "recipe_ingredient",
    Field("recipe_id", "reference recipe", requires=IS_NOT_EMPTY()),
    Field("ingredient_id", "reference ingredient", requires=IS_NOT_EMPTY()),
    Field("quantity_per_serving", "float", default=1.0, requires=IS_FLOAT_IN_RANGE(0.01, None)),
)

db.commit()
