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