"use strict";

let app = {}
app.confg = {
    data: function() {
        return{

        }
    },
    methods: {
        load_everything: function() {
            // this will be used to run the inital gets on the homepage
        }

    }
};
app.vue = Vue.createApp(app.confg).mount("#app");
app.vue.load_everything();

// to handle our mutliple instructions steps, insert the, as an array then do
// instruction_steps = "\n::\n".join(data["instruction_steps"])
// this will allow us to keep the steps in one string seperated by "\n::\n"
// then when we have to retrieve some steps we can use this line
// steps = recipe.instruction_steps.split("\n::\n")
// which will allow us to split it back into an array format for displaying